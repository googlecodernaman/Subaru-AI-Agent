"""
Intelligent Product Analyzer for comprehensive product research and analysis
"""
import re
import json
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from ..utils.logging import get_logger

logger = get_logger(__name__)

@dataclass
class ProductAnalysis:
    """Comprehensive product analysis result"""
    basic_info: Dict[str, Any]
    specifications: Dict[str, Any]
    pricing_analysis: Dict[str, Any]
    quality_indicators: Dict[str, Any]
    feature_analysis: Dict[str, Any]
    comparison_metrics: Dict[str, Any]
    risk_assessment: Dict[str, Any]
    recommendation_score: float

class IntelligentProductAnalyzer:
    """Intelligent product analyzer for comprehensive research"""
    
    def __init__(self):
        self.logger = get_logger(__name__)
        self.specification_patterns = self._load_specification_patterns()
        self.feature_keywords = self._load_feature_keywords()
        self.quality_indicators = self._load_quality_indicators()
    
    def _load_specification_patterns(self) -> Dict[str, re.Pattern]:
        """Load regex patterns for extracting specifications"""
        return {
            "storage": re.compile(r'(\d+)\s*(GB|TB|MB)', re.IGNORECASE),
            "ram": re.compile(r'(\d+)\s*(GB|MB)\s*(?:RAM|Memory)', re.IGNORECASE),
            "screen_size": re.compile(r'(\d+(?:\.\d+)?)\s*(?:inch|"|inches)', re.IGNORECASE),
            "resolution": re.compile(r'(\d+)\s*x\s*(\d+)', re.IGNORECASE),
            "processor": re.compile(r'(Intel|AMD|Snapdragon|MediaTek|Apple)\s+([A-Za-z0-9\s]+)', re.IGNORECASE),
            "battery": re.compile(r'(\d+)\s*(mAh|mAH|MAH)', re.IGNORECASE),
            "camera": re.compile(r'(\d+)\s*(MP|megapixel)', re.IGNORECASE),
            "weight": re.compile(r'(\d+(?:\.\d+)?)\s*(g|kg|grams?|kilograms?)', re.IGNORECASE),
            "dimensions": re.compile(r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)', re.IGNORECASE),
            "warranty": re.compile(r'(\d+)\s*(year|month|day)s?\s*(?:warranty|guarantee)', re.IGNORECASE),
            "color": re.compile(r'(black|white|blue|red|green|yellow|purple|pink|silver|gold|gray|grey)', re.IGNORECASE),
            "connectivity": re.compile(r'(WiFi|Bluetooth|USB|HDMI|Ethernet|5G|4G|LTE)', re.IGNORECASE),
            "os": re.compile(r'(Windows|macOS|iOS|Android|Linux|Chrome OS)', re.IGNORECASE)
        }
    
    def _load_feature_keywords(self) -> Dict[str, List[str]]:
        """Load feature keywords for categorization"""
        return {
            "performance": [
                "fast", "speed", "performance", "powerful", "efficient", "responsive",
                "smooth", "lag-free", "high-performance", "optimized"
            ],
            "display": [
                "display", "screen", "resolution", "brightness", "contrast", "color",
                "HD", "4K", "retina", "OLED", "LCD", "LED", "touchscreen"
            ],
            "battery": [
                "battery", "power", "charge", "life", "endurance", "long-lasting",
                "quick charge", "wireless charging", "fast charging"
            ],
            "camera": [
                "camera", "photo", "video", "recording", "megapixel", "zoom",
                "autofocus", "stabilization", "night mode", "portrait"
            ],
            "storage": [
                "storage", "memory", "space", "capacity", "GB", "TB", "expandable"
            ],
            "connectivity": [
                "wifi", "bluetooth", "usb", "connectivity", "wireless", "5G", "4G",
                "ethernet", "hdmi", "port", "jack"
            ],
            "design": [
                "design", "build", "material", "durable", "lightweight", "compact",
                "sleek", "premium", "ergonomic", "waterproof", "dustproof"
            ],
            "software": [
                "software", "os", "operating system", "app", "interface", "user-friendly",
                "intuitive", "customizable", "updates"
            ]
        }
    
    def _load_quality_indicators(self) -> Dict[str, List[str]]:
        """Load quality indicators"""
        return {
            "positive": [
                "excellent", "outstanding", "amazing", "fantastic", "perfect",
                "high-quality", "premium", "durable", "reliable", "trusted",
                "award-winning", "best-selling", "top-rated", "recommended"
            ],
            "negative": [
                "poor", "terrible", "awful", "disappointing", "cheap", "flimsy",
                "unreliable", "defective", "broken", "faulty", "low-quality"
            ],
            "neutral": [
                "average", "decent", "okay", "standard", "basic", "normal",
                "acceptable", "adequate", "satisfactory"
            ]
        }
    
    def analyze_product(self, product_data: Dict[str, Any], user_preferences: Dict[str, Any] = None) -> ProductAnalysis:
        """Comprehensive product analysis"""
        
        try:
            # Extract basic information
            basic_info = self._extract_basic_info(product_data)
            
            # Extract and analyze specifications
            specifications = self._extract_specifications(product_data)
            
            # Analyze pricing
            pricing_analysis = self._analyze_pricing(product_data, user_preferences)
            
            # Analyze quality indicators
            quality_indicators = self._analyze_quality_indicators(product_data)
            
            # Analyze features
            feature_analysis = self._analyze_features(product_data, user_preferences)
            
            # Generate comparison metrics
            comparison_metrics = self._generate_comparison_metrics(
                basic_info, specifications, pricing_analysis, quality_indicators
            )
            
            # Assess risks
            risk_assessment = self._assess_risks(product_data, specifications, quality_indicators)
            
            # Calculate recommendation score
            recommendation_score = self._calculate_recommendation_score(
                pricing_analysis, quality_indicators, feature_analysis, 
                comparison_metrics, risk_assessment, user_preferences
            )
            
            return ProductAnalysis(
                basic_info=basic_info,
                specifications=specifications,
                pricing_analysis=pricing_analysis,
                quality_indicators=quality_indicators,
                feature_analysis=feature_analysis,
                comparison_metrics=comparison_metrics,
                risk_assessment=risk_assessment,
                recommendation_score=recommendation_score
            )
            
        except Exception as e:
            self.logger.error(f"Product analysis failed: {e}")
            return self._create_empty_analysis()
    
    def _extract_basic_info(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract basic product information"""
        return {
            "title": product_data.get("title", "").strip(),
            "price": product_data.get("price", "").strip(),
            "rating": self._parse_rating(product_data.get("rating", "")),
            "reviews_count": self._parse_reviews_count(product_data.get("reviews", "")),
            "url": product_data.get("url", ""),
            "image_url": product_data.get("image_url", ""),
            "availability": product_data.get("availability", ""),
            "seller": product_data.get("seller", "")
        }
    
    def _extract_specifications(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and structure specifications"""
        specs = {}
        text_content = self._get_text_content(product_data)
        
        for spec_type, pattern in self.specification_patterns.items():
            matches = pattern.findall(text_content)
            if matches:
                if spec_type in ["resolution", "dimensions"]:
                    specs[spec_type] = matches[0] if isinstance(matches[0], tuple) else matches
                else:
                    specs[spec_type] = matches[0] if isinstance(matches[0], str) else matches
        
        # Extract additional specs from structured data
        if "specs" in product_data and isinstance(product_data["specs"], dict):
            specs.update(product_data["specs"])
        
        return specs
    
    def _analyze_pricing(self, product_data: Dict[str, Any], user_preferences: Dict[str, Any] = None) -> Dict[str, Any]:
        """Analyze pricing and value"""
        price_text = product_data.get("price", "")
        price_value = self._parse_price(price_text)
        
        analysis = {
            "raw_price": price_text,
            "numeric_price": price_value,
            "currency": self._extract_currency(price_text),
            "value_assessment": "unknown"
        }
        
        if price_value and user_preferences:
            budget = user_preferences.get("budget", {})
            budget_min = budget.get("min")
            budget_max = budget.get("max")
            
            if budget_min and budget_max:
                if price_value < budget_min:
                    analysis["value_assessment"] = "below_budget"
                elif price_value > budget_max:
                    analysis["value_assessment"] = "above_budget"
                else:
                    analysis["value_assessment"] = "within_budget"
        
        return analysis
    
    def _analyze_quality_indicators(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze quality indicators from text"""
        text_content = self._get_text_content(product_data).lower()
        
        positive_count = sum(1 for word in self.quality_indicators["positive"] if word in text_content)
        negative_count = sum(1 for word in self.quality_indicators["negative"] if word in text_content)
        neutral_count = sum(1 for word in self.quality_indicators["neutral"] if word in text_content)
        
        total_indicators = positive_count + negative_count + neutral_count
        
        if total_indicators == 0:
            quality_score = 0.5  # Neutral if no indicators
        else:
            quality_score = (positive_count - negative_count + neutral_count * 0.5) / total_indicators
        
        return {
            "positive_indicators": positive_count,
            "negative_indicators": negative_count,
            "neutral_indicators": neutral_count,
            "quality_score": max(0, min(1, quality_score)),
            "confidence": min(1.0, total_indicators / 10)  # More indicators = higher confidence
        }
    
    def _analyze_features(self, product_data: Dict[str, Any], user_preferences: Dict[str, Any] = None) -> Dict[str, Any]:
        """Analyze product features"""
        text_content = self._get_text_content(product_data).lower()
        
        feature_scores = {}
        for category, keywords in self.feature_keywords.items():
            score = sum(1 for keyword in keywords if keyword in text_content)
            feature_scores[category] = min(1.0, score / len(keywords))
        
        # Check against user preferences
        preference_alignment = {}
        if user_preferences:
            must_have = user_preferences.get("features", {}).get("must_have", [])
            for feature in must_have:
                feature_lower = feature.lower()
                found = any(feature_lower in text_content for keyword_list in self.feature_keywords.values() 
                           for keyword in keyword_list if feature_lower in keyword)
                preference_alignment[feature] = found
        
        return {
            "feature_scores": feature_scores,
            "preference_alignment": preference_alignment,
            "total_features_detected": sum(feature_scores.values())
        }
    
    def _generate_comparison_metrics(self, basic_info: Dict[str, Any], specifications: Dict[str, Any], 
                                   pricing_analysis: Dict[str, Any], quality_indicators: Dict[str, Any]) -> Dict[str, Any]:
        """Generate metrics for comparison"""
        
        metrics = {
            "price_score": 0.5,  # Will be calculated relative to other products
            "quality_score": quality_indicators.get("quality_score", 0.5),
            "feature_richness": 0.5,  # Will be calculated based on features
            "review_score": 0.5,  # Based on rating and review count
            "value_score": 0.5  # Overall value assessment
        }
        
        # Calculate review score
        rating = basic_info.get("rating")
        reviews_count = basic_info.get("reviews_count", 0)
        
        if rating:
            metrics["review_score"] = rating / 5.0  # Normalize to 0-1
        
        # Adjust for review count (more reviews = more reliable)
        if reviews_count > 0:
            reliability_factor = min(1.0, reviews_count / 100)  # Cap at 100 reviews
            metrics["review_score"] *= reliability_factor
        
        return metrics
    
    def _assess_risks(self, product_data: Dict[str, Any], specifications: Dict[str, Any], 
                     quality_indicators: Dict[str, Any]) -> Dict[str, Any]:
        """Assess potential risks"""
        
        risks = []
        risk_level = "low"
        
        # Check for missing critical information
        if not product_data.get("title"):
            risks.append("Missing product title")
        
        if not product_data.get("price"):
            risks.append("Missing price information")
        
        # Check quality indicators
        if quality_indicators.get("negative_indicators", 0) > quality_indicators.get("positive_indicators", 0):
            risks.append("Negative quality indicators detected")
            risk_level = "medium"
        
        # Check for low ratings
        rating = self._parse_rating(product_data.get("rating", ""))
        if rating and rating < 3.0:
            risks.append("Low rating detected")
            risk_level = "high"
        
        # Check for low review count
        reviews_count = self._parse_reviews_count(product_data.get("reviews", ""))
        if reviews_count and reviews_count < 5:
            risks.append("Low review count - limited reliability")
            if risk_level == "low":
                risk_level = "medium"
        
        return {
            "risks": risks,
            "risk_level": risk_level,
            "risk_score": self._calculate_risk_score(risks, risk_level)
        }
    
    def _calculate_recommendation_score(self, pricing_analysis: Dict[str, Any], quality_indicators: Dict[str, Any],
                                      feature_analysis: Dict[str, Any], comparison_metrics: Dict[str, Any],
                                      risk_assessment: Dict[str, Any], user_preferences: Dict[str, Any] = None) -> float:
        """Calculate overall recommendation score"""
        
        # Base score from quality and features
        base_score = (
            quality_indicators.get("quality_score", 0.5) * 0.4 +
            comparison_metrics.get("review_score", 0.5) * 0.3 +
            feature_analysis.get("total_features_detected", 0) * 0.1
        )
        
        # Adjust for pricing if within budget
        if pricing_analysis.get("value_assessment") == "within_budget":
            base_score += 0.1
        elif pricing_analysis.get("value_assessment") == "above_budget":
            base_score -= 0.2
        
        # Adjust for risks
        risk_score = risk_assessment.get("risk_score", 0.5)
        base_score *= risk_score
        
        # Adjust for user preferences
        if user_preferences and feature_analysis.get("preference_alignment"):
            alignment_score = sum(feature_analysis["preference_alignment"].values()) / len(feature_analysis["preference_alignment"])
            base_score += alignment_score * 0.2
        
        return max(0, min(1, base_score))
    
    def _get_text_content(self, product_data: Dict[str, Any]) -> str:
        """Extract all text content from product data"""
        text_parts = []
        
        for key, value in product_data.items():
            if isinstance(value, str):
                text_parts.append(value)
            elif isinstance(value, dict):
                text_parts.append(self._get_text_content(value))
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str):
                        text_parts.append(item)
                    elif isinstance(item, dict):
                        text_parts.append(self._get_text_content(item))
        
        return " ".join(text_parts)
    
    def _parse_rating(self, rating_text: str) -> Optional[float]:
        """Parse rating from text"""
        try:
            match = re.search(r'(\d+\.?\d*)', rating_text)
            if match:
                return float(match.group(1))
        except:
            pass
        return None
    
    def _parse_reviews_count(self, reviews_text: str) -> Optional[int]:
        """Parse reviews count from text"""
        try:
            match = re.search(r'(\d+)', reviews_text.replace(',', ''))
            if match:
                return int(match.group(1))
        except:
            pass
        return None
    
    def _parse_price(self, price_text: str) -> Optional[float]:
        """Parse price from text"""
        try:
            # Remove currency symbols and commas
            cleaned = re.sub(r'[₹$€£,]', '', price_text)
            match = re.search(r'(\d+(?:\.\d+)?)', cleaned)
            if match:
                return float(match.group(1))
        except:
            pass
        return None
    
    def _extract_currency(self, price_text: str) -> str:
        """Extract currency from price text"""
        if '₹' in price_text:
            return 'INR'
        elif '$' in price_text:
            return 'USD'
        elif '€' in price_text:
            return 'EUR'
        elif '£' in price_text:
            return 'GBP'
        else:
            return 'INR'  # Default
    
    def _calculate_risk_score(self, risks: List[str], risk_level: str) -> float:
        """Calculate risk score"""
        base_scores = {"low": 1.0, "medium": 0.7, "high": 0.4}
        base_score = base_scores.get(risk_level, 0.5)
        
        # Reduce score based on number of risks
        risk_penalty = len(risks) * 0.1
        return max(0.1, base_score - risk_penalty)
    
    def _create_empty_analysis(self) -> ProductAnalysis:
        """Create empty analysis for error cases"""
        return ProductAnalysis(
            basic_info={},
            specifications={},
            pricing_analysis={},
            quality_indicators={},
            feature_analysis={},
            comparison_metrics={},
            risk_assessment={},
            recommendation_score=0.0
        )
