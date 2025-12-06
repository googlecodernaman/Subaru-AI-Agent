"""
Elasticsearch integration for product caching and fast retrieval.
Uses official Elasticsearch Python client from https://www.elastic.co/

This module provides:
- Product caching with TTL (time-to-live)
- Full-text semantic search across cached products
- Price range and filter aggregations
- User search history tracking
- Cache statistics and health monitoring
"""

import os
import asyncio
import hashlib
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
import json
import logging

logger = logging.getLogger(__name__)

# Check if elasticsearch is available
try:
    from elasticsearch import Elasticsearch, AsyncElasticsearch
    from elasticsearch.exceptions import NotFoundError, ConnectionError as ESConnectionError
    ES_AVAILABLE = True
except ImportError:
    ES_AVAILABLE = False
    logger.warning("Elasticsearch package not installed. Run: pip install elasticsearch>=8.0.0")


@dataclass
class CachedProduct:
    """Product structure for Elasticsearch indexing"""
    id: str
    title: str
    price: float
    currency: str
    rating: Optional[float]
    reviews_count: Optional[int]
    url: str
    site: str
    category: str
    brand: Optional[str]
    specs: Dict[str, Any]
    image_url: Optional[str]
    in_stock: bool
    scraped_at: datetime
    expires_at: datetime
    search_keywords: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Elasticsearch indexing"""
        data = asdict(self)
        data['scraped_at'] = self.scraped_at.isoformat()
        data['expires_at'] = self.expires_at.isoformat()
        return data


class ElasticsearchProductCache:
    """
    Elasticsearch-based product cache for the shopping agent.
    
    Features:
    - Fast full-text search with relevance scoring
    - Price range filtering
    - TTL-based automatic expiration
    - Multi-site product aggregation
    - Search history and analytics
    """
    
    # Index names
    PRODUCTS_INDEX = "subaru_products"
    SEARCHES_INDEX = "subaru_searches"
    ANALYTICS_INDEX = "subaru_analytics"
    
    def __init__(
        self,
        es_host: str = None,
        es_cloud_id: str = None,
        es_api_key: str = None,
        default_ttl_hours: int = 24
    ):
        """
        Initialize Elasticsearch client.
        
        Args:
            es_host: Elasticsearch host URL (e.g., "http://localhost:9200")
            es_cloud_id: Elastic Cloud ID (for managed service)
            es_api_key: API key for authentication
            default_ttl_hours: Default cache TTL in hours
        """
        self.default_ttl_hours = default_ttl_hours
        self.connected = False
        self.client = None
        self.async_client = None
        
        if not ES_AVAILABLE:
            logger.error("Elasticsearch package not available")
            return
        
        # Get connection details from environment or parameters
        es_host = es_host or os.getenv("ELASTICSEARCH_HOST", "http://localhost:9200")
        es_cloud_id = es_cloud_id or os.getenv("ELASTICSEARCH_CLOUD_ID")
        es_api_key = es_api_key or os.getenv("ELASTICSEARCH_API_KEY")
        
        try:
            if es_cloud_id and es_api_key:
                # Connect to Elastic Cloud
                self.client = Elasticsearch(
                    cloud_id=es_cloud_id,
                    api_key=es_api_key
                )
                self.async_client = AsyncElasticsearch(
                    cloud_id=es_cloud_id,
                    api_key=es_api_key
                )
            else:
                # Connect to local/self-hosted Elasticsearch
                self.client = Elasticsearch([es_host])
                self.async_client = AsyncElasticsearch([es_host])
            
            # Test connection
            if self.client.ping():
                self.connected = True
                logger.info(f"✅ Connected to Elasticsearch at {es_host or 'Elastic Cloud'}")
                self._create_indices()
            else:
                logger.warning("⚠️ Elasticsearch ping failed")
                
        except ESConnectionError as e:
            logger.warning(f"⚠️ Could not connect to Elasticsearch: {e}")
            logger.info("💡 To enable caching, start Elasticsearch: docker run -d --name elasticsearch -p 9200:9200 -e 'discovery.type=single-node' -e 'xpack.security.enabled=false' elasticsearch:8.11.0")
        except Exception as e:
            logger.warning(f"⚠️ Elasticsearch initialization error: {e}")
    
    def _create_indices(self):
        """Create Elasticsearch indices with proper mappings"""
        
        # Products index mapping
        products_mapping = {
            "settings": {
                "number_of_shards": 1,
                "number_of_replicas": 0,
                "analysis": {
                    "analyzer": {
                        "product_analyzer": {
                            "type": "custom",
                            "tokenizer": "standard",
                            "filter": ["lowercase", "snowball"]
                        }
                    }
                }
            },
            "mappings": {
                "properties": {
                    "id": {"type": "keyword"},
                    "title": {
                        "type": "text",
                        "analyzer": "product_analyzer",
                        "fields": {
                            "keyword": {"type": "keyword"}
                        }
                    },
                    "price": {"type": "float"},
                    "currency": {"type": "keyword"},
                    "rating": {"type": "float"},
                    "reviews_count": {"type": "integer"},
                    "url": {"type": "keyword"},
                    "site": {"type": "keyword"},
                    "category": {"type": "keyword"},
                    "brand": {"type": "keyword"},
                    "specs": {"type": "object", "enabled": True},
                    "image_url": {"type": "keyword"},
                    "in_stock": {"type": "boolean"},
                    "scraped_at": {"type": "date"},
                    "expires_at": {"type": "date"},
                    "search_keywords": {"type": "text", "analyzer": "product_analyzer"}
                }
            }
        }
        
        # Searches index mapping (for analytics)
        searches_mapping = {
            "mappings": {
                "properties": {
                    "query": {"type": "text"},
                    "user_id": {"type": "keyword"},
                    "session_id": {"type": "keyword"},
                    "timestamp": {"type": "date"},
                    "results_count": {"type": "integer"},
                    "cache_hit": {"type": "boolean"},
                    "selected_product_id": {"type": "keyword"},
                    "search_strategy": {"type": "object"}
                }
            }
        }
        
        # Create indices if they don't exist
        for index_name, mapping in [
            (self.PRODUCTS_INDEX, products_mapping),
            (self.SEARCHES_INDEX, searches_mapping)
        ]:
            try:
                if not self.client.indices.exists(index=index_name):
                    self.client.indices.create(index=index_name, body=mapping)
                    logger.info(f"✅ Created index: {index_name}")
            except Exception as e:
                logger.warning(f"Could not create index {index_name}: {e}")
    
    def _generate_product_id(self, product: Dict[str, Any], site: str) -> str:
        """Generate unique product ID based on URL"""
        url = product.get('url', '')
        return hashlib.md5(f"{site}:{url}".encode()).hexdigest()
    
    async def cache_products(
        self,
        products: List[Dict[str, Any]],
        site: str,
        category: str = "general",
        search_keywords: List[str] = None,
        ttl_hours: int = None
    ) -> int:
        """
        Cache scraped products in Elasticsearch.
        
        Args:
            products: List of product dictionaries from scraping
            site: Source site (e.g., "amazon", "flipkart")
            category: Product category
            search_keywords: Keywords associated with this search
            ttl_hours: Cache TTL in hours (uses default if not specified)
            
        Returns:
            Number of products cached
        """
        if not self.connected or not self.async_client:
            logger.debug("Elasticsearch not connected, skipping cache")
            return 0
        
        ttl_hours = ttl_hours or self.default_ttl_hours
        now = datetime.utcnow()
        expires = now + timedelta(hours=ttl_hours)
        cached_count = 0
        
        for product in products:
            try:
                # Extract price as float
                price_value = product.get('price_value') or product.get('price_numeric')
                if price_value is None:
                    price_str = str(product.get('price', '0'))
                    import re
                    price_match = re.search(r'[\d,]+\.?\d*', price_str.replace(',', ''))
                    price_value = float(price_match.group()) if price_match else 0.0
                
                doc = {
                    'id': self._generate_product_id(product, site),
                    'title': product.get('title', 'Unknown'),
                    'price': float(price_value),
                    'currency': 'INR',
                    'rating': product.get('rating'),
                    'reviews_count': product.get('reviews_count'),
                    'url': product.get('url', ''),
                    'site': site,
                    'category': category,
                    'brand': product.get('brand'),
                    'specs': product.get('specs', {}),
                    'image_url': product.get('image_url'),
                    'in_stock': product.get('in_stock', True),
                    'scraped_at': now.isoformat(),
                    'expires_at': expires.isoformat(),
                    'search_keywords': search_keywords or []
                }
                
                await self.async_client.index(
                    index=self.PRODUCTS_INDEX,
                    id=doc['id'],
                    document=doc
                )
                cached_count += 1
                
            except Exception as e:
                logger.warning(f"Failed to cache product: {e}")
        
        if cached_count > 0:
            logger.info(f"✅ Cached {cached_count} products from {site} in Elasticsearch")
        
        return cached_count
    
    async def search_cached_products(
        self,
        keywords: str,
        max_price: float = None,
        min_price: float = None,
        min_rating: float = None,
        sites: List[str] = None,
        category: str = None,
        limit: int = 50,
        include_expired: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Search cached products using Elasticsearch full-text search.
        
        Args:
            keywords: Search keywords
            max_price: Maximum price filter
            min_price: Minimum price filter  
            min_rating: Minimum rating filter
            sites: Filter by specific sites
            category: Filter by category
            limit: Maximum results to return
            include_expired: Include expired cache entries
            
        Returns:
            List of matching products with relevance scores
        """
        if not self.connected or not self.async_client:
            return []
        
        # Build the query
        must_clauses = [
            {
                "multi_match": {
                    "query": keywords,
                    "fields": ["title^3", "search_keywords^2", "brand^2", "specs.*"],
                    "type": "best_fields",
                    "fuzziness": "AUTO",
                    "operator": "or",
                    "minimum_should_match": "50%"
                }
            }
        ]
        
        filter_clauses = []
        
        # Only include fresh products by default
        if not include_expired:
            filter_clauses.append({
                "range": {"expires_at": {"gte": "now"}}
            })
        
        # Price filters
        if max_price is not None or min_price is not None:
            price_range = {}
            if max_price is not None:
                price_range["lte"] = max_price
            if min_price is not None:
                price_range["gte"] = min_price
            filter_clauses.append({"range": {"price": price_range}})
        
        # Rating filter
        if min_rating is not None:
            filter_clauses.append({"range": {"rating": {"gte": min_rating}}})
        
        # Site filter
        if sites:
            filter_clauses.append({"terms": {"site": sites}})
        
        # Category filter
        if category:
            filter_clauses.append({"term": {"category": category}})
        
        query_body = {
            "query": {
                "bool": {
                    "must": must_clauses,
                    "filter": filter_clauses
                }
            },
            "size": limit,
            "sort": [
                {"_score": {"order": "desc"}},
                {"rating": {"order": "desc", "missing": "_last"}},
                {"reviews_count": {"order": "desc", "missing": "_last"}}
            ],
            "_source": True
        }
        
        try:
            response = await self.async_client.search(
                index=self.PRODUCTS_INDEX,
                body=query_body
            )
            
            results = []
            for hit in response['hits']['hits']:
                product = hit['_source']
                product['_relevance_score'] = hit['_score']
                product['_cache_source'] = 'elasticsearch'
                results.append(product)
            
            if results:
                logger.info(f"✅ ES Cache HIT: Found {len(results)} products for '{keywords}'")
            
            return results
            
        except Exception as e:
            logger.warning(f"Elasticsearch search error: {e}")
            return []
    
    async def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        if not self.connected:
            return {"connected": False, "message": "Elasticsearch not connected"}
        
        try:
            # Count total products
            total_response = await self.async_client.count(index=self.PRODUCTS_INDEX)
            total = total_response['count']
            
            # Count fresh (non-expired) products
            fresh_response = await self.async_client.count(
                index=self.PRODUCTS_INDEX,
                body={"query": {"range": {"expires_at": {"gte": "now"}}}}
            )
            fresh = fresh_response['count']
            
            # Get site breakdown
            site_agg = await self.async_client.search(
                index=self.PRODUCTS_INDEX,
                body={
                    "size": 0,
                    "aggs": {
                        "sites": {"terms": {"field": "site", "size": 20}}
                    }
                }
            )
            
            sites = {
                bucket['key']: bucket['doc_count']
                for bucket in site_agg['aggregations']['sites']['buckets']
            }
            
            return {
                "connected": True,
                "total_products": total,
                "fresh_products": fresh,
                "expired_products": total - fresh,
                "products_by_site": sites,
                "cache_hit_ratio": "N/A"  # Would need to track this
            }
            
        except Exception as e:
            return {"connected": True, "error": str(e)}
    
    async def log_search(
        self,
        query: str,
        user_id: str = None,
        session_id: str = None,
        results_count: int = 0,
        cache_hit: bool = False,
        selected_product_id: str = None,
        search_strategy: Dict[str, Any] = None
    ):
        """Log a search for analytics"""
        if not self.connected:
            return
        
        try:
            doc = {
                'query': query,
                'user_id': user_id,
                'session_id': session_id,
                'timestamp': datetime.utcnow().isoformat(),
                'results_count': results_count,
                'cache_hit': cache_hit,
                'selected_product_id': selected_product_id,
                'search_strategy': search_strategy
            }
            
            await self.async_client.index(
                index=self.SEARCHES_INDEX,
                document=doc
            )
            
        except Exception as e:
            logger.warning(f"Failed to log search: {e}")
    
    async def cleanup_expired(self) -> int:
        """Remove expired products from cache"""
        if not self.connected:
            return 0
        
        try:
            response = await self.async_client.delete_by_query(
                index=self.PRODUCTS_INDEX,
                body={
                    "query": {
                        "range": {
                            "expires_at": {"lt": "now"}
                        }
                    }
                }
            )
            
            deleted = response.get('deleted', 0)
            if deleted > 0:
                logger.info(f"🧹 Cleaned up {deleted} expired products from cache")
            return deleted
            
        except Exception as e:
            logger.warning(f"Cache cleanup error: {e}")
            return 0
    
    def is_available(self) -> bool:
        """Check if Elasticsearch is available and connected"""
        return self.connected and self.client is not None
    
    async def close(self):
        """Close Elasticsearch connections"""
        if self.async_client:
            await self.async_client.close()
        if self.client:
            self.client.close()


# Singleton instance
_es_cache_instance: Optional[ElasticsearchProductCache] = None

def get_elasticsearch_cache() -> ElasticsearchProductCache:
    """Get or create Elasticsearch cache singleton"""
    global _es_cache_instance
    if _es_cache_instance is None:
        _es_cache_instance = ElasticsearchProductCache()
    return _es_cache_instance
