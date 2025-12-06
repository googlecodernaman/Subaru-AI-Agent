"""
Named Entity Recognition for product information extraction
"""
import re
import os
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass

# Provide a stub 'pipeline' so tests patching 'src.perception.ner.pipeline' succeed
try:
    from transformers import pipeline  # type: ignore
except Exception:  # pragma: no cover - fallback when transformers not installed
    def pipeline(*args, **kwargs):  # type: ignore
        return None
from ..utils.logging import get_logger

logger = get_logger(__name__)

@dataclass
class NamedEntity:
    """Named entity recognition result"""
    text: str
    label: str
    start: int
    end: int
    confidence: float

class NERExtractor:
    """Named Entity Recognition for product information extraction"""
    
    def __init__(self):
        self.patterns = {
            "price": re.compile(r'₹?\s*(\d{1,3}(?:,\d{3})*(?:\.\d{2})?)', re.IGNORECASE),
            "rating": re.compile(r'(\d+\.?\d*)\s*(?:stars?|★|⭐)', re.IGNORECASE),
            "percentage": re.compile(r'(\d+(?:\.\d+)?)\s*%', re.IGNORECASE),
            "currency": re.compile(r'₹|Rs\.?|INR|USD|\$', re.IGNORECASE),
            "url": re.compile(r'https?://[^\s]+', re.IGNORECASE),
            "email": re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
            "phone": re.compile(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'),
            "dimension": re.compile(r'(\d+(?:\.\d+)?)\s*(?:x|×)\s*(\d+(?:\.\d+)?)\s*(?:x|×)?\s*(\d+(?:\.\d+)?)?', re.IGNORECASE),
            "weight": re.compile(r'(\d+(?:\.\d+)?)\s*(?:kg|g|gm|grams?|kilograms?)', re.IGNORECASE),
            "storage": re.compile(r'(\d+(?:\.\d+)?)\s*(?:GB|TB|MB)', re.IGNORECASE),
            "ram": re.compile(r'(\d+(?:\.\d+)?)\s*(?:GB|MB)\s*(?:RAM|ram)', re.IGNORECASE),
            "camera": re.compile(r'(\d+(?:\.\d+)?)\s*(?:MP|megapixel)', re.IGNORECASE),
            "battery": re.compile(r'(\d+(?:\.\d+)?)\s*(?:mAh|mah|MAH)', re.IGNORECASE),
            "screen": re.compile(r'(\d+(?:\.\d+)?)\s*(?:inch|inches|"|in)', re.IGNORECASE),
        }
        
        # Initialize DistilBERT model for NER
        self.ner_model = None
        self.tokenizer = None
        self._load_model()
    
    def _load_model(self):
        """Load DistilBERT model for NER"""
        try:
            # For now, skip BERT model loading to avoid heavy dependencies
            # In production, you would load the model here
            logger.info("Using regex-only NER extraction (BERT model disabled for lightweight setup)")
            self.ner_model = None
            
        except Exception as e:
            logger.warning(f"Failed to load DistilBERT model: {e}. Using regex fallback only.")
            self.ner_model = None
    
    def extract(self, text: str) -> Dict[str, Any]:
        """Extract product information from text"""
        if not text or not text.strip():
            return {}
        
        extracted_data = {}
        
        # Extract using regex patterns
        regex_data = self._extract_with_regex(text)
        extracted_data.update(regex_data)
        
        # Extract using DistilBERT if available
        if self.ner_model:
            try:
                bert_data = self._extract_with_bert(text)
                extracted_data.update(bert_data)
            except Exception as e:
                logger.warning(f"BERT extraction failed: {e}")
        
        # Extract product title
        title = self._extract_title(text)
        if title:
            extracted_data["title"] = title
        
        # Extract specifications
        specs = self._extract_specifications(text)
        if specs:
            extracted_data["specs"] = specs
        
        # Extract reviews/sentiment
        reviews = self._extract_reviews(text)
        if reviews:
            extracted_data["reviews"] = reviews
        
        return extracted_data
    
    def _extract_with_regex(self, text: str) -> Dict[str, Any]:
        """Extract information using regex patterns"""
        data = {}
        
        # Extract price - pick the largest numeric value that looks like a price (>= 100)
        price_matches = self.patterns["price"].findall(text)
        if price_matches:
            cleaned = []
            for m in price_matches:
                val = m.replace(',', '')
                try:
                    f = float(val)
                    cleaned.append(f)
                except ValueError:
                    continue
            if cleaned:
                # choose max to avoid picking small stray numbers like screen sizes
                data["price"] = max(cleaned)
        
        # Extract rating
        rating_matches = self.patterns["rating"].findall(text)
        if rating_matches:
            try:
                data["rating"] = float(rating_matches[0])
            except ValueError:
                data["rating"] = rating_matches[0]
        
        # Extract storage first
        storage_matches = self.patterns["storage"].findall(text)
        if storage_matches:
            data["storage"] = storage_matches[0]
        
        # Extract RAM ensuring it's not the same as storage capture
        ram_matches = self.patterns["ram"].findall(text)
        if ram_matches:
            # pick first that differs from storage
            chosen_ram = None
            for r in ram_matches:
                if r != data.get("storage"):
                    chosen_ram = r
                    break
            if not chosen_ram:
                chosen_ram = ram_matches[0]
            data["ram"] = chosen_ram
        else:
            # Fallback: look for 'RAM:' prefix style e.g. "RAM: 12GB"
            ram_label_pattern = re.compile(r'RAM\s*[:|-]?\s*(\d+(?:\.\d+)?)\s*(?:GB|MB)', re.IGNORECASE)
            alt = ram_label_pattern.findall(text)
            if alt:
                # alt returns list of number strings, ensure differs from storage
                candidate = alt[0]
                if candidate != data.get("storage"):
                    data["ram"] = candidate
                elif len(alt) > 1:
                    data["ram"] = alt[1]
                else:
                    # If only one and same as storage but we have multiple storage matches, pick second storage as RAM
                    if storage_matches and len(storage_matches) > 1:
                        sec = storage_matches[1]
                        if sec != data.get("storage"):
                            data["ram"] = sec

        # Heuristic override: if RAM equals storage or missing, try to infer a realistic RAM value (<= 64)
        if ("ram" not in data or data["ram"] == data.get("storage")):
            # Find all numeric+GB tokens
            gb_tokens = re.findall(r'(\d+(?:\.\d+)?)\s*GB', text, re.IGNORECASE)
            if gb_tokens:
                # Prefer smallest value > 1 and <= 64 that's different from storage
                storage_val = None
                try:
                    storage_val = float(data.get("storage")) if data.get("storage") else None
                except ValueError:
                    storage_val = None
                candidates = []
                for tok in gb_tokens:
                    try:
                        f = float(tok)
                        candidates.append(f)
                    except ValueError:
                        continue
                plausible = [c for c in candidates if 1 <= c <= 64 and (storage_val is None or c != storage_val)]
                if plausible:
                    # Pick max plausible (e.g., 12 over 8 if both present)
                    ram_val = int(max(plausible)) if max(plausible).is_integer() else max(plausible)
                    data["ram"] = str(ram_val)
        
        # Extract camera
        camera_matches = self.patterns["camera"].findall(text)
        if camera_matches:
            data["camera"] = camera_matches[0]
        
        # Extract battery
        battery_matches = self.patterns["battery"].findall(text)
        if battery_matches:
            data["battery"] = battery_matches[0]
        
        # Extract screen size
        screen_matches = self.patterns["screen"].findall(text)
        if screen_matches:
            data["screen_size"] = screen_matches[0]
        
        return data
    
    def _extract_with_bert(self, text: str) -> Dict[str, Any]:
        """Extract information using DistilBERT NER"""
        if not self.ner_model:
            return {}
        
        try:
            # Limit text length to avoid token limits
            if len(text) > 512:
                text = text[:512]
            
            entities = self.ner_model(text)
            
            data = {}
            for entity in entities:
                label = entity["entity_group"]
                value = entity["word"]
                confidence = entity["score"]
                
                # Map NER labels to our data structure
                if label == "MONEY" and "price" not in data:
                    data["price"] = value
                elif label == "PERCENT" and "discount" not in data:
                    data["discount"] = value
                elif label == "ORG" and "brand" not in data:
                    data["brand"] = value
                elif label == "PRODUCT" and "product_name" not in data:
                    data["product_name"] = value
            
            return data
            
        except Exception as e:
            logger.error(f"BERT NER extraction failed: {e}")
            return {}
    
    def _extract_title(self, text: str) -> Optional[str]:
        """Extract product title from text"""
        # Look for common title patterns
        title_patterns = [
            r'<h1[^>]*>(.*?)</h1>',
            r'<h2[^>]*>(.*?)</h2>',
            r'class="[^"]*title[^"]*"[^>]*>(.*?)<',
            r'data-testid="[^"]*title[^"]*"[^>]*>(.*?)<',
            r'id="[^"]*title[^"]*"[^>]*>(.*?)<'
        ]
        
        for pattern in title_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE | re.DOTALL)
            if matches:
                title = matches[0].strip()
                if title and len(title) > 3:
                    return title
        
        # Fallback: look for the first meaningful text
        lines = text.split('\n')
        for line in lines:
            line = line.strip()
            if line and len(line) > 10 and len(line) < 200:
                # Skip common non-title patterns
                if not any(skip in line.lower() for skip in ['price', 'rating', 'add to cart', 'buy now']):
                    return line
        
        return None
    
    def _extract_specifications(self, text: str) -> Dict[str, Any]:
        """Extract product specifications"""
        specs = {}
        
        # Common specification patterns
        spec_patterns = {
            "color": r'(?:color|colour):\s*([^,\n]+)',
            "material": r'(?:material|made of):\s*([^,\n]+)',
            "warranty": r'(?:warranty|guarantee):\s*([^,\n]+)',
            "weight": r'(?:weight):\s*([^,\n]+)',
            "dimensions": r'(?:dimensions|size):\s*([^,\n]+)',
            "brand": r'(?:brand|manufacturer):\s*([^,\n]+)',
            "model": r'(?:model|model number):\s*([^,\n]+)',
            "sku": r'(?:sku|product code):\s*([^,\n]+)',
        }
        
        for spec_name, pattern in spec_patterns.items():
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                specs[spec_name] = matches[0].strip()
        
        return specs
    
    def _extract_reviews(self, text: str) -> Dict[str, Any]:
        """Extract review information"""
        reviews = {}
        
        # Extract review count
        review_count_patterns = [
            r'(\d+)\s*(?:reviews?|ratings?)',
            r'(?:reviews?|ratings?):\s*(\d+)',
            r'(\d+)\s*(?:customer\s+)?reviews?'
        ]
        
        # Direct pattern for lines like "Reviews: 2,500 customer reviews"
        direct_match = re.findall(r'Reviews?:\s*([\d,]+)', text, re.IGNORECASE)
        best_count = 0
        if direct_match:
            for dm in direct_match:
                try:
                    val = int(dm.replace(',', ''))
                    if val > best_count:
                        best_count = val
                except ValueError:
                    pass
        # Fallback to generic patterns if still zero
        if best_count == 0:
            for pattern in review_count_patterns:
                matches = re.findall(pattern, text, re.IGNORECASE)
                for m in matches:
                    cleaned = m.replace(',', '')
                    try:
                        val = int(cleaned)
                        if val > best_count:
                            best_count = val
                    except ValueError:
                        continue
        if best_count:
            reviews["count"] = best_count
        
        # Extract review text snippets
        review_text_patterns = [
            r'"([^"]{20,200})"',  # Quoted text
            r'★\s*([^★\n]{10,100})',  # Text after star rating
        ]
        
        review_snippets = []
        for pattern in review_text_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match.strip()) > 10:
                    review_snippets.append(match.strip())
        
        if review_snippets:
            reviews["snippets"] = review_snippets[:3]  # Limit to 3 snippets
        
        return reviews
    
    def extract_entities(self, text: str) -> List[NamedEntity]:
        """Extract named entities from text (legacy method)"""
        entities = []
        
        for label, pattern in self.patterns.items():
            for match in pattern.finditer(text):
                entity = NamedEntity(
                    text=match.group(),
                    label=label,
                    start=match.start(),
                    end=match.end(),
                    confidence=0.9
                )
                entities.append(entity)
        
        return entities
