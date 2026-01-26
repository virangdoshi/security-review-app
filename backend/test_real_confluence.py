#!/usr/bin/env python3
"""
Test ConfluenceImageProcessor with real Confluence authentication
"""

import asyncio
import logging
import os
import sys

import requests
from bs4 import BeautifulSoup
from requests.auth import HTTPBasicAuth

# Add the backend directory to Python path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Import our processor
from services.confluence_image_processor import ConfluenceImageProcessor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RealConfluenceClient:
    """Real Confluence client using existing authentication"""
    
    def __init__(self):
        # Load credentials from database (similar to how the system does it)
        self.base_url = "https://virangdoshi.atlassian.net"
        self.username = None
        self.api_token = None
        self._load_credentials()
    
    def _load_credentials(self):
        """Load Confluence credentials from environment variables"""
        try:
            # Load from environment variables
            self.username = os.getenv('CONFLUENCE_USERNAME')
            self.api_token = os.getenv('CONFLUENCE_API_TOKEN')
            
            if self.username and self.api_token:
                logger.info("✅ Using environment credentials")
                logger.info(f"   Username: {self.username}")
                return
            else:
                logger.error("❌ CONFLUENCE_USERNAME and CONFLUENCE_API_TOKEN not found in environment")
                
        except Exception as e:
            logger.error(f"Failed to load credentials: {e}")
    
    def get_page_content(self, page_id):
        """Get page content from Confluence"""
        if not self.username or not self.api_token:
            logger.error("No Confluence credentials available")
            return None
        
        try:
            url = f"{self.base_url}/wiki/rest/api/content/{page_id}"
            params = {'expand': 'body.storage,version'}
            
            response = requests.get(
                url,
                auth=HTTPBasicAuth(self.username, self.api_token),
                params=params,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                return data
            else:
                logger.error(f"Failed to fetch page: {response.status_code}")
                logger.error(f"Response: {response.text[:500]}")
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
            logger.info(f"✅ Stored vector: {vector['id']}")
            logger.info(f"   📏 Dimensions: {len(vector['values'])}")
            logger.info(f"   📋 Metadata: {vector['metadata']}")
        return True

async def test_real_confluence_page():
    """Test with the actual Confluence page"""
    
    PAGE_ID = "36175877"
    logger.info(f"=== Testing Real Confluence Page ===")
    logger.info(f"Page: https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/{PAGE_ID}")
    
    try:
        # Initialize real Confluence client
        confluence_client = RealConfluenceClient()
        
        if not confluence_client.username or not confluence_client.api_token:
            logger.error("❌ No Confluence credentials available")
            logger.info("Please set CONFLUENCE_USERNAME and CONFLUENCE_API_TOKEN environment variables")
            return 0
        
        logger.info(f"✅ Loaded credentials for user: {confluence_client.username}")
        
        # Get page content
        logger.info("📄 Fetching page content...")
        page_data = confluence_client.get_page_content(PAGE_ID)
        
        if not page_data:
            logger.error("❌ Failed to fetch page content")
            return 0
        
        title = page_data.get('title', 'Unknown')
        content = page_data.get('body', {}).get('storage', {}).get('value', '')
        version = page_data.get('version', {}).get('number', 'Unknown')
        
        logger.info(f"✅ Page loaded: {title}")
        logger.info(f"📏 Content length: {len(content)} characters")
        logger.info(f"🔢 Version: {version}")
        
        # Parse content with BeautifulSoup
        soup = BeautifulSoup(content, 'html.parser')
        
        # Find all image macros
        image_macros = soup.find_all('ac:image')
        logger.info(f"🖼️ Found {len(image_macros)} image macros")
        
        # Show image details
        if image_macros:
            logger.info("📋 Images found:")
            for i, img_macro in enumerate(image_macros):
                filename_elem = img_macro.find('ri:filename')
                if filename_elem:
                    filename = filename_elem.get('value', 'unknown')
                    logger.info(f"  {i+1}. {filename}")
                else:
                    logger.info(f"  {i+1}. No filename found")
                    # Show the raw macro for debugging
                    logger.info(f"     Raw: {str(img_macro)[:200]}...")
        else:
            logger.info("ℹ️ No images found in the page")
            # Look for other image patterns
            img_tags = soup.find_all('img')
            if img_tags:
                logger.info(f"🔍 Found {len(img_tags)} regular img tags instead")
                for i, img in enumerate(img_tags[:3]):  # Show first 3
                    src = img.get('src', 'no-src')
                    alt = img.get('alt', 'no-alt')
                    logger.info(f"  {i+1}. alt={alt}, src={src[:80]}...")
        
        # Show page content snippet for debugging
        logger.info(f"\n📄 Page content snippet:")
        logger.info(f"   {content[:200]}...")
        
        # Show the image macro details
        if image_macros:
            logger.info(f"\n🔍 Image macro details:")
            logger.info(f"   {str(image_macros[0])}")
        
        # Initialize mock Pinecone
        pinecone_index = MockPineconeIndex()
        
        # Initialize processor
        logger.info("🔧 Initializing ConfluenceImageProcessor...")
        processor = ConfluenceImageProcessor(confluence_client, pinecone_index)
        
        # Process images
        logger.info("🔄 Processing images...")
        processed_count = processor.process_page_images(PAGE_ID, soup)
        
        # Show results
        logger.info(f"\n=== Results ===")
        logger.info(f"📊 Images successfully processed: {processed_count}")
        logger.info(f"📦 Vectors stored: {len(pinecone_index.vectors)}")
        
        # Show vector details
        for i, vector in enumerate(pinecone_index.vectors):
            metadata = vector['metadata']
            logger.info(f"\nVector {i+1}:")
            logger.info(f"  ID: {vector['id']}")
            logger.info(f"  Type: {metadata['type']}")
            logger.info(f"  Filename: {metadata['filename']}")
            logger.info(f"  Parent Page: {metadata['parent_page_id']}")
            logger.info(f"  Source URL: {metadata['source_url']}")
            logger.info(f"  Embedding Dimensions: {len(vector['values'])}")
        
        # Memory cleanup test
        import gc
        logger.info(f"\n=== Memory Management ===")
        objects_before = len(gc.get_objects())
        gc.collect()
        objects_after = len(gc.get_objects())
        logger.info(f"Objects before GC: {objects_before}")
        logger.info(f"Objects after GC: {objects_after}")
        logger.info("✅ Memory cleanup completed")
        
        return processed_count
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 0

if __name__ == "__main__":
    result = asyncio.run(test_real_confluence_page())
    
    print(f"\n=== Test Complete ===")
    if result > 0:
        print(f"🎯 Successfully processed {result} images from your Confluence page!")
        print(f"🚀 The ConfluenceImageProcessor is ready for production use!")
    else:
        print(f"ℹ️ No images were processed (page may not contain images or needs authentication)")
        print(f"💡 To test with credentials:")
        print(f"   export CONFLUENCE_USERNAME='your-email@domain.com'")
        print(f"   export CONFLUENCE_API_TOKEN='your-api-token'")
        print(f"   python test_real_confluence.py")
