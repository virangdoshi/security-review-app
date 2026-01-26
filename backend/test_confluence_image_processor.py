#!/usr/bin/env python3
"""
Test script for ConfluenceImageProcessor

This script tests the image processing functionality with a real Confluence page.
"""

import asyncio
import logging
import os
import sys

import pinecone
import requests
import torch
from bs4 import BeautifulSoup
from PIL import Image
from requests.auth import HTTPBasicAuth
from sentence_transformers import SentenceTransformer

# Add the backend directory to Python path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Import our processor
from services.confluence_image_processor import ConfluenceImageProcessor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MockConfluenceClient:
    """Mock Confluence client for testing"""
    
    def __init__(self, base_url, username, api_token):
        self.base_url = base_url
        self.username = username
        self.api_token = api_token
    
    def get_page_content(self, page_id):
        """Get page content from Confluence"""
        try:
            url = f"{self.base_url}/wiki/rest/api/content/{page_id}"
            params = {'expand': 'body.storage'}
            
            response = requests.get(
                url,
                auth=HTTPBasicAuth(self.username, self.api_token),
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get('body', {}).get('storage', {}).get('value', '')
            else:
                logger.error(f"Failed to fetch page: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error fetching page content: {e}")
            return None


class MockPineconeIndex:
    """Mock Pinecone index for testing"""
    
    def __init__(self):
        self.vectors = []
        logger.info("Mock Pinecone index initialized")
    
    def upsert(self, vectors, namespace=None):
        """Mock upsert operation"""
        for vector in vectors:
            self.vectors.append(vector)
            logger.info(f"Mock upsert: {vector['id']} -> {vector['metadata']}")
        return True
    
    def get_vectors(self):
        """Get all stored vectors for inspection"""
        return self.vectors


async def test_image_processor():
    """Test the ConfluenceImageProcessor with real data"""
    
    # Configuration
    CONFLUENCE_URL = "https://virangdoshi.atlassian.net"
    PAGE_ID = "36175877"
    
    # Get credentials from environment or use placeholders
    username = os.getenv('CONFLUENCE_USERNAME', 'your-email@example.com')
    api_token = os.getenv('CONFLUENCE_API_TOKEN', 'your-api-token')
    
    if username == 'your-email@example.com' or api_token == 'your-api-token':
        logger.error("Please set CONFLUENCE_USERNAME and CONFLUENCE_API_TOKEN environment variables")
        return
    
    logger.info(f"Testing with Confluence page: {CONFLUENCE_URL}/wiki/spaces/SD/pages/{PAGE_ID}")
    
    try:
        # Initialize mock clients
        confluence_client = MockConfluenceClient(CONFLUENCE_URL, username, api_token)
        pinecone_index = MockPineconeIndex()
        
        # Initialize the processor
        logger.info("Initializing ConfluenceImageProcessor...")
        processor = ConfluenceImageProcessor(confluence_client, pinecone_index)
        
        # Get page content
        logger.info("Fetching page content...")
        page_content = confluence_client.get_page_content(PAGE_ID)
        
        if not page_content:
            logger.error("Failed to fetch page content")
            return
        
        logger.info(f"Page content length: {len(page_content)} characters")
        
        # Parse with BeautifulSoup
        soup = BeautifulSoup(page_content, 'lxml-xml')
        
        # Find all image macros first
        image_macros = soup.find_all('ac:image')
        logger.info(f"Found {len(image_macros)} image macros in the page")
        
        # Print image details
        for i, img_macro in enumerate(image_macros):
            filename_elem = img_macro.find('ri:filename')
            if filename_elem:
                filename = filename_elem.get('value', 'unknown')
                logger.info(f"  Image {i+1}: {filename}")
        
        # Process images
        logger.info("Starting image processing...")
        processed_count = processor.process_page_images(PAGE_ID, soup)
        
        # Show results
        logger.info(f"Processing complete! Successfully processed {processed_count} images")
        
        # Show stored vectors
        vectors = pinecone_index.get_vectors()
        logger.info(f"Total vectors stored: {len(vectors)}")
        
        for vector in vectors:
            metadata = vector['metadata']
            logger.info(f"Vector: {vector['id']}")
            logger.info(f"  Type: {metadata['type']}")
            logger.info(f"  Filename: {metadata['filename']}")
            logger.info(f"  Source URL: {metadata['source_url']}")
            logger.info(f"  Vector dimension: {len(vector['values'])}")
        
        # Test memory cleanup
        logger.info("Testing memory cleanup...")
        import gc
        gc.collect()
        logger.info("Memory cleanup completed")
        
        return processed_count
        
    except Exception as e:
        logger.error(f"Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 0


async def test_with_sample_data():
    """Test with sample Confluence HTML data"""
    
    logger.info("Testing with sample Confluence data...")
    
    # Sample Confluence HTML with images
    sample_html = '''
    <div>
        <h2>Test Page with Images</h2>
        <p>This is a test page with some images.</p>
        <ac:image><ri:filename value="diagram.png"/></ac:image>
        <p>Here's another image:</p>
        <ac:image><ri:filename value="architecture.jpg"/></ac:image>
        <ac:image><ri:filename value="icon.png"/></ac:image>
    </div>
    '''
    
    try:
        # Initialize mock clients
        confluence_client = MockConfluenceClient("https://test.atlassian.net", "test", "test")
        pinecone_index = MockPineconeIndex()
        
        # Initialize processor
        processor = ConfluenceImageProcessor(confluence_client, pinecone_index)
        
        # Parse sample HTML
        soup = BeautifulSoup(sample_html, 'lxml-xml')
        
        # Process images (this will fail to download but test the parsing logic)
        processed_count = processor.process_page_images("12345", soup)
        
        logger.info(f"Sample test completed. Processed: {processed_count} images")
        
        return processed_count
        
    except Exception as e:
        logger.error(f"Sample test failed: {e}")
        return 0


def check_dependencies():
    """Check if all required dependencies are available"""
    
    logger.info("Checking dependencies...")
    
    dependencies = {
        'torch': torch,
        'sentence_transformers': SentenceTransformer,
        'PIL': Image,
        'bs4': BeautifulSoup,
        'requests': requests,
        'pinecone': pinecone
    }
    
    missing = []
    for name, module in dependencies.items():
        try:
            if module:
                logger.info(f"✓ {name} available")
            else:
                logger.error(f"✗ {name} not available")
                missing.append(name)
        except:
            logger.error(f"✗ {name} not available")
            missing.append(name)
    
    if missing:
        logger.error(f"Missing dependencies: {missing}")
        logger.info("Install with: pip install torch sentence-transformers pillow beautifulsoup4 requests pinecone-client")
        return False
    
    logger.info("All dependencies available!")
    return True


async def main():
    """Main test function"""
    
    logger.info("=== ConfluenceImageProcessor Test ===")
    
    # Check dependencies first
    if not check_dependencies():
        return
    
    # Test with sample data first
    logger.info("\n1. Testing with sample data...")
    await test_with_sample_data()
    
    # Test with real Confluence page
    logger.info("\n2. Testing with real Confluence page...")
    result = await test_image_processor()
    
    logger.info(f"\n=== Test Complete ===")
    logger.info(f"Real page test result: {result} images processed")


if __name__ == "__main__":
    # Run the test
    asyncio.run(main())
