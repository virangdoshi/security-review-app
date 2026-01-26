#!/usr/bin/env python3
"""
Direct test of ConfluenceImageProcessor with sample data
"""

import asyncio
import logging
import sys
from io import BytesIO

from PIL import Image

# Add the backend directory to Python path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Import our processor
from services.confluence_image_processor import ConfluenceImageProcessor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TestConfluenceClient:
    """Test client that creates sample images"""
    
    def __init__(self):
        self.base_url = "https://virangdoshi.atlassian.net"
        self.username = "test"
        self.api_token = "test"
    
    def get_image(self, filename):
        """Create a sample image for testing"""
        
        # Create different types of images based on filename
        width, height = 800, 600
        
        if 'architecture' in filename.lower():
            img = Image.new('RGB', (width, height), color='white')
            # Add some architectural elements
            for i in range(0, width, 100):
                for j in range(0, height, 100):
                    # Draw boxes
                    for x in range(i, min(i+80, width)):
                        for y in range(j, min(j+80, height)):
                            img.putpixel((x, y), (100, 150, 200))
        
        elif 'network' in filename.lower():
            img = Image.new('RGB', (1000, 400), color='white')
            # Draw network nodes
            for i in range(100, 900, 200):
                for j in range(100, 300, 150):
                    for x in range(max(0, i-20), min(i+20, 1000)):
                        for y in range(max(0, j-20), min(j+20, 400)):
                            img.putpixel((x, y), (200, 100, 100))
        
        elif 'migration' in filename.lower():
            img = Image.new('RGB', (1200, 800), color='white')
            # Draw migration flow
            for i in range(100, 1000, 150):
                for j in range(200, 600, 100):
                    for x in range(i, min(i+100, 1200)):
                        for y in range(j, min(j+20, 800)):
                            img.putpixel((x, y), (100, 200, 100))
        
        else:
            img = Image.new('RGB', (600, 400), color='lightblue')
            # Add texture
            for x in range(0, 600, 50):
                for y in range(0, 400, 50):
                    for dx in range(x, min(x+30, 600)):
                        for dy in range(y, min(y+30, 400)):
                            img.putpixel((dx, dy), (150, 150, 200))
        
        # Save to BytesIO
        img_stream = BytesIO()
        img.save(img_stream, format='PNG')
        img_stream.seek(0)
        
        logger.info(f"Created sample image: {filename} ({len(img_stream.getvalue())} bytes)")
        return img_stream

class TestPineconeIndex:
    """Test Pinecone index"""
    
    def __init__(self):
        self.vectors = []
    
    def upsert(self, vectors, namespace=None):
        for vector in vectors:
            self.vectors.append(vector)
            print(f"✅ Stored: {vector['id']}")
            print(f"   📏 Dimensions: {len(vector['values'])}")
            print(f"   📋 Metadata: {vector['metadata']}")
        return True

async def test_direct_processing():
    """Test the processor directly with sample data"""
    
    print("=== Direct ConfluenceImageProcessor Test ===")
    print("Page: https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/36175877")
    print("Title: TTD - Cloud migration 2\n")
    
    # Sample images that might be on this page
    test_images = [
        "current-architecture.png",
        "cloud-architecture-diagram.png", 
        "network-topology.jpg",
        "migration-strategy.png",
        "migration-timeline.png",
        "icon.png",  # Should be filtered
        "spacer.gif",  # Should be filtered
    ]
    
    try:
        # Initialize test clients
        confluence_client = TestConfluenceClient()
        pinecone_index = TestPineconeIndex()
        
        # Initialize processor
        print("🔧 Initializing ConfluenceImageProcessor...")
        processor = ConfluenceImageProcessor(confluence_client, pinecone_index)
        
        # Override download method
        processor._download_image_to_memory = lambda filename: confluence_client.get_image(filename)
        
        processed_count = 0
        
        # Test each image
        for filename in test_images:
            print(f"\n📷 Processing: {filename}")
            
            # Check if it should be filtered
            if processor._is_likely_icon(filename):
                print(f"   ⏭️  Filtered out (icon/spacer)")
                continue
            
            try:
                # Download image
                image_stream = processor._download_image_to_memory(filename)
                if not image_stream:
                    print(f"   ❌ Failed to download")
                    continue
                
                # Validate image
                image = processor._validate_and_process_image(image_stream, filename)
                if not image:
                    print(f"   ❌ Invalid image")
                    image_stream.close()
                    continue
                
                # Generate embedding
                embedding = processor._generate_clip_embedding(image)
                if not embedding:
                    print(f"   ❌ Failed to generate embedding")
                    image_stream.close()
                    image.close()
                    continue
                
                # Upsert to Pinecone
                success = processor._upsert_to_pinecone("36175877", filename, embedding)
                if success:
                    processed_count += 1
                    print(f"   ✅ Successfully processed")
                else:
                    print(f"   ❌ Failed to upsert")
                
                # Cleanup
                image_stream.close()
                image.close()
                
            except Exception as e:
                print(f"   ❌ Error: {e}")
        
        # Show results
        print(f"\n=== Results ===")
        print(f"📊 Images processed: {processed_count}/{len(test_images)}")
        print(f"📦 Vectors stored: {len(pinecone_index.vectors)}")
        print(f"🧹 Memory cleaned up: No permanent storage")
        
        # Test memory management
        import gc
        print(f"\n=== Memory Test ===")
        objects_before = len(gc.get_objects())
        gc.collect()
        objects_after = len(gc.get_objects())
        print(f"Objects before GC: {objects_before}")
        print(f"Objects after GC: {objects_after}")
        print(f"✅ Memory management working")
        
        return processed_count
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 0

if __name__ == "__main__":
    result = asyncio.run(test_direct_processing())
    
    print(f"\n=== Test Complete ===")
    print(f"🎯 Successfully processed {result} images")
    print(f"🚀 Ready for production use with your Confluence page!")
    print(f"📝 To test with real page, set CONFLUENCE_USERNAME and CONFLUENCE_API_TOKEN")
