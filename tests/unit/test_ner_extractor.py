"""
Unit tests for NER extractor
"""
import pytest
from unittest.mock import Mock, patch
from src.perception.ner import NERExtractor

class TestNERExtractor:
    """Test NER extractor"""
    
    @pytest.fixture
    def ner_extractor(self):
        """Create NER extractor instance"""
        with patch('src.perception.ner.pipeline') as mock_pipeline:
            mock_pipeline.return_value = None  # Disable BERT model for testing
            return NERExtractor()
    
    def test_extract_price(self, ner_extractor):
        """Test price extraction"""
        text = "The price is ₹19,999 and it's a great deal!"
        result = ner_extractor.extract(text)
        
        assert "price" in result
        assert result["price"] == 19999.0
    
    def test_extract_rating(self, ner_extractor):
        """Test rating extraction"""
        text = "This product has 4.5 stars and great reviews"
        result = ner_extractor.extract(text)
        
        assert "rating" in result
        assert result["rating"] == 4.5
    
    def test_extract_storage(self, ner_extractor):
        """Test storage extraction"""
        text = "This phone comes with 128GB storage and 8GB RAM"
        result = ner_extractor.extract(text)
        
        assert "storage" in result
        assert result["storage"] == "128"
        assert "ram" in result
        assert result["ram"] == "8"
    
    def test_extract_camera(self, ner_extractor):
        """Test camera extraction"""
        text = "The camera is 108MP with excellent quality"
        result = ner_extractor.extract(text)
        
        assert "camera" in result
        assert result["camera"] == "108"
    
    def test_extract_battery(self, ner_extractor):
        """Test battery extraction"""
        text = "Battery capacity is 5000mAh for all-day usage"
        result = ner_extractor.extract(text)
        
        assert "battery" in result
        assert result["battery"] == "5000"
    
    def test_extract_screen_size(self, ner_extractor):
        """Test screen size extraction"""
        text = "The screen is 6.1 inches with OLED display"
        result = ner_extractor.extract(text)
        
        assert "screen_size" in result
        assert result["screen_size"] == "6.1"
    
    def test_extract_title_from_html(self, ner_extractor):
        """Test title extraction from HTML"""
        text = '<h1>Samsung Galaxy S21</h1><p>Great phone with amazing features</p>'
        result = ner_extractor.extract(text)
        
        assert "title" in result
        assert result["title"] == "Samsung Galaxy S21"
    
    def test_extract_specifications(self, ner_extractor):
        """Test specification extraction"""
        text = "Color: Black, Material: Metal, Warranty: 1 year"
        result = ner_extractor.extract(text)
        
        assert "specs" in result
        specs = result["specs"]
        assert specs["color"] == "Black"
        assert specs["material"] == "Metal"
        assert specs["warranty"] == "1 year"
    
    def test_extract_reviews(self, ner_extractor):
        """Test review extraction"""
        text = "This product has 1250 reviews and customers love it!"
        result = ner_extractor.extract(text)
        
        assert "reviews" in result
        reviews = result["reviews"]
        assert reviews["count"] == 1250
    
    def test_extract_empty_text(self, ner_extractor):
        """Test extraction with empty text"""
        result = ner_extractor.extract("")
        assert result == {}
        
        result = ner_extractor.extract(None)
        assert result == {}
    
    def test_extract_complex_product_description(self, ner_extractor):
        """Test extraction from complex product description"""
        text = """
        Samsung Galaxy S21 Ultra
        Price: ₹99,999
        Rating: 4.3 stars
        Storage: 256GB
        RAM: 12GB
        Camera: 108MP
        Battery: 5000mAh
        Screen: 6.8 inches
        Color: Phantom Black
        Warranty: 1 year
        Reviews: 2,500 customer reviews
        """
        
        result = ner_extractor.extract(text)
        
        # Check all extracted fields
        assert result["title"] == "Samsung Galaxy S21 Ultra"
        assert result["price"] == 99999.0
        assert result["rating"] == 4.3
        assert result["storage"] == "256"
        assert result["ram"] == "12"
        assert result["camera"] == "108"
        assert result["battery"] == "5000"
        assert result["screen_size"] == "6.8"
        
        # Check specifications
        assert "specs" in result
        specs = result["specs"]
        assert specs["color"] == "Phantom Black"
        assert specs["warranty"] == "1 year"
        
        # Check reviews
        assert "reviews" in result
        reviews = result["reviews"]
        assert reviews["count"] == 2500
