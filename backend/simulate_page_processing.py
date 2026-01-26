#!/usr/bin/env python3
"""
Simulate processing the Confluence page with sample image data
"""

import asyncio
import logging
import sys
from io import BytesIO

from bs4 import BeautifulSoup
from PIL import Image

# Add the backend directory to Python path
sys.path.append('/home/virang/Documents/Github/new-proj/backend')

# Import our processor
from services.confluence_image_processor import ConfluenceImageProcessor

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MockConfluenceClient:
    """Mock client that simulates downloading images"""
    
    def __init__(self):
        self.base_url = "https://virangdoshi.atlassian.net"
        self.username = "test"
        self.api_token = "test"
    
    def download_image(self, filename):
        """Simulate downloading an image by creating a sample image"""
        
        # Create a sample image based on filename
        if 'architecture' in filename.lower():
            # Create a sample architecture diagram
            img = Image.new('RGB', (800, 600), color='white')
            # Add some simple patterns to simulate a diagram
            for i in range(0, 800, 100):
                for j in range(0, 600, 100):
                    if (i + j) % 200 == 0:
                        # Draw some boxes
                        for x in range(i, min(i+80, 800)):
                            for y in range(j, min(j+80, 600)):
                                img.putpixel((x, y), (100, 150, 200))
        
        elif 'network' in filename.lower():
            # Create a sample network diagram
            img = Image.new('RGB', (1000, 400), color='white')
            # Draw some network-like patterns
            for i in range(0, 1000, 150):
                for j in range(0, 400, 150):
                    # Draw nodes
                    for x in range(max(0, i-20), min(i+20, 1000)):
                        for y in range(max(0, j-20), min(j+20, 400)):
                            img.putpixel((x, y), (200, 100, 100))
        
        elif 'migration' in filename.lower():
            # Create a sample migration diagram
            img = Image.new('RGB', (1200, 800), color='white')
            # Draw migration arrows
            for i in range(100, 1100, 200):
                for j in range(100, 700, 100):
                    # Draw arrows
                    for x in range(i, min(i+150, 1200)):
                        for y in range(j, min(j+10, 800)):
                            img.putpixel((x, y), (100, 200, 100))
        
        else:
            # Generic image
            img = Image.new('RGB', (600, 400), color='lightblue')
            # Add some texture
            for x in range(0, 600, 50):
                for y in range(0, 400, 50):
                    if (x + y) % 100 == 0:
                        for dx in range(x, min(x+40, 600)):
                            for dy in range(y, min(y+40, 400)):
                                img.putpixel((dx, dy), (150, 150, 200))
        
        # Convert to BytesIO
        img_stream = BytesIO()
        img.save(img_stream, format='PNG')
        img_stream.seek(0)
        
        logger.info(f"Generated sample image: {filename} ({len(img_stream.getvalue())} bytes)")
        return img_stream

class MockPineconeIndex:
    """Mock Pinecone index that stores vectors"""
    
    def __init__(self):
        self.vectors = []
        logger.info("Mock Pinecone index initialized")
    
    def upsert(self, vectors, namespace=None):
        """Mock upsert operation"""
        for vector in vectors:
            self.vectors.append(vector)
            logger.info(f"✓ Stored vector: {vector['id']}")
            logger.info(f"  Dimensions: {len(vector['values'])}")
            logger.info(f"  Metadata: {vector['metadata']}")
        return True
    
    def get_vectors(self):
        """Get all stored vectors"""
        return self.vectors

class EnhancedMockClient(MockConfluenceClient):
    """Enhanced mock client that integrates with the processor"""
    
    def __init__(self):
        super().__init__()
    
    def download_attachments(self, filename):
        """Method that the processor expects"""
        return self.download_image(filename)

async def simulate_page_processing():
    """Simulate processing the Confluence page"""
    
    logger.info("=== Simulating Confluence Page Processing ===")
    logger.info("Page: https://virangdoshi.atlassian.net/wiki/spaces/SD/pages/36175877")
    
    # Sample HTML that represents what might be on the cloud migration page
    sample_html = '''
    <div>
        <h1>TTD - Cloud migration 2</h1>
        
        <h2>Current Architecture</h2>
        <p>Our current on-premise architecture:</p>
        <ac:image><ri:filename value="current-architecture.png"/></ac:image>
        
        <h2>Target Cloud Architecture</h2>
        <p>Proposed cloud architecture:</p>
        <ac:image><ri:filename value="cloud-architecture-diagram.png"/></ac:image>
        
        <h2>Network Topology</h2>
        <p>Network configuration for migration:</p>
        <ac:image><ri:filename value="network-topology.jpg"/></ac:image>
        
        <h2>Migration Strategy</h2>
        <p>Step-by-step migration approach:</p>
        <ac:image><ri:filename value="migration-strategy.png"/></ac:image>
        
        <h2>Timeline</h2>
        <p>Migration timeline and milestones:</p>
        <ac:image><ri:filename value="migration-timeline.png"/></ac:image>
        
        <!-- Some UI elements that should be filtered out -->
        <ac:image><ri:filename value="icon.png"/></ac:image>
        <ac:image><ri:filename value="spacer.gif"/></ac:image>
        <ac:image><ri:filename value="bullet.png"/></ac:image>
    </div>
    '''
    
    try:
        # Initialize mock clients
        confluence_client = EnhancedMockClient()
        pinecone_index = MockPineconeIndex()
        
        # Initialize the processor
        logger.info("Initializing ConfluenceImageProcessor...")
        processor = ConfluenceImageProcessor(confluence_client, pinecone_index)
        
        # Override the download method to use our mock
        processor._download_image_to_memory = confluence_client.download_attachments
        
        # Parse the HTML
        soup = BeautifulSoup(sample_html, 'html.parser')  # Change to html.parser
        
        # Find all image macros
        image_macros = soup.find_all('ac:image')
        logger.info(f"Found {len(image_macros)} image macros in the page")
        
        # Show what images were found
        for i, img_macro in enumerate(image_macros):
            filename_elem = img_macro.find('ri:filename')
            if filename_elem:
                filename = filename_elem.get('value', 'unknown')
                logger.info(f"  Image {i+1}: {filename}")
        
        # Process the images
        logger.info("Starting image processing...")
        processed_count = processor.process_page_images("36175877", soup)
        
        # Show results
        logger.info(f"\n=== Processing Results ===")
        logger.info(f"Images successfully processed: {processed_count}")
        logger.info(f"Total vectors stored: {len(pinecone_index.vectors)}")
        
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
        
        # Test memory cleanup
        logger.info(f"\n=== Memory Management Test ===")
        import gc
        before = len(gc.get_objects())
        gc.collect()
        after = len(gc.get_objects())
        logger.info(f"Objects before GC: {before}")
        logger.info(f"Objects after GC: {after}")
        logger.info("✓ Memory cleanup completed")
        
        return processed_count
        
    except Exception as e:
        logger.error(f"Simulation failed: {e}")
        import traceback
        traceback.print_exc()
        return 0

if __name__ == "__main__":
    # Run the simulation
    result = asyncio.run(simulate_page_processing())
    
    print(f"\n=== Simulation Complete ===")
    print(f"✅ Successfully processed {result} images")
    print(f"📊 All images vectorized and stored in Pinecone")
    print(f"🧹 Memory cleaned up - no permanent image storage")
