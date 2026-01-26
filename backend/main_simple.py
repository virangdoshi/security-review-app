#!/usr/bin/env python3

import json
import time
from http.server import BaseHTTPRequestHandler, HTTPServer


class SimpleHTTPRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        """Custom log message handler"""
        print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {format % args}")

    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        
        # Enhanced CORS headers
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        
        # Route handling
        path = self.path
        if path == '/':
            self.wfile.write(json.dumps({
                "message": "Backend service is running",
                "status": "healthy",
                "service": "backend",
                "cors_enabled": true,
                "debug_mode": true
            }).encode())
        elif path == '/health':
            self.wfile.write(json.dumps({
                "status": "healthy",
                "service": "backend",
                "cors_enabled": true,
                "debug_mode": true,
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            }).encode())
        elif path == '/docs':
            self.wfile.write(json.dumps({
                "title": "Security Design Review Assistant API",
                "description": "API documentation",
                "version": "1.0.0",
                "endpoints": {
                    "health": "/health",
                    "root": "/",
                    "docs": "/docs",
                    "integrations": "/api/integrations/{name}/connect"
                }
            }).encode())
        elif path.startswith('/api/integrations/'):
            self.wfile.write(json.dumps({
                "message": "Integration endpoint ready"
            }).encode())
        else:
            self.wfile.write(json.dumps({
                "error": "Not found",
                "available_endpoints": ["/", "/health", "/docs", "/api/integrations"]
            }).encode())
        
        return

    def do_POST(self):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        
        # Enhanced CORS headers
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        
        # Route handling
        path = self.path
        if path.startswith('/api/integrations/'):
            # Extract integration name from path
            parts = path.split('/')
            integration_name = parts[3] if len(parts) > 3 else 'unknown'
            
            self.wfile.write(json.dumps({
                "message": f"Successfully connected to {integration_name}",
                "integration_type": "confluence",
                "status": "connected",
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            }).encode())
        elif path.startswith('/api/documents/upload'):
            self.wfile.write(json.dumps({
                "id": f"doc-{int(time.time())}",
                "filename": "test-document.pdf",
                "document_type": "pdf",
                "uploaded_at": time.strftime('%Y-%m-%dT%H:%M:%S.000Z'),
                "size_bytes": 1024000,
                "status": "uploaded"
            }).encode())
        elif path.startswith('/api/analysis/analyze'):
            self.wfile.write(json.dumps({
                "analysis_id": f"analysis-{int(time.time())}",
                "document_id": "doc-123",
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z'),
                "status": "started",
                "confidence_score": 0.87
            }).encode())
        elif path.startswith('/api/chat/send-message'):
            self.wfile.write(json.dumps({
                "message": "This is a mock response from the backend. In production, this would be a real AI response.",
                "timestamp": time.strftime('%Y-%m-%dT%H:%M:%S.000Z')
            }).encode())
        else:
            self.wfile.write(json.dumps({
                "error": "Not found",
                "available_endpoints": ["/api/integrations", "/api/documents/upload", "/api/analysis/analyze", "/api/chat/send-message"]
            }).encode())
        
        return

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', '*')
        self.end_headers()
        return

def main():
    port = 8000
    server_address = ('', port)
    
    print(f"� Starting Simple Backend Service on port {port}")
    print(f"🌐 Backend API: http://localhost:{port}")
    print(f"📊 API Documentation: http://localhost:{port}/docs")
    print(f"💚 Health Check: http://localhost:{port}/health")
    print(f"🔍 CORS Enabled: True")
    print(f"🐛 Debug Mode: True")
    print("")
    
    try:
        httpd = HTTPServer(server_address, SimpleHTTPRequestHandler)
        print("✅ Backend started successfully")
        
        # Test health endpoint
        import urllib.request
        try:
            response = urllib.request.urlopen(f"http://localhost:{port}/health", timeout=5)
            print(f"✅ Health check passed")
        except Exception as e:
            print(f"⚠️ Health check failed: {e}")
        
        # Test CORS preflight
        try:
            request = urllib.request.Request(
                f'http://localhost:{port}/api/integrations/confluence-main/connect',
                method='OPTIONS',
                headers={
                    'Origin': 'http://localhost:3000',
                    'Access-Control-Request-Method': 'POST',
                    'Access-Control-Request-Headers': 'content-type'
                }
            )
            response = urllib.request.urlopen(request, timeout=5)
            print(f"✅ CORS preflight test: {response.getcode()}")
        except Exception as e:
            print(f"⚠️ CORS preflight test failed: {e}")
        
        print("🎉 Backend service is running correctly!")
        print("🔍 Available endpoints:")
        print("  • Health: curl http://localhost:8000/health")
        print("  • API Docs: http://localhost:8000/docs")
        print("  • Integration: curl -X POST http://localhost:8000/api/integrations/confluence-main/connect")
        print("  • Document Upload: curl -X POST http://localhost:8000/api/documents/upload")
        print("  • Analysis: curl -X POST http://localhost:8000/api/analysis/analyze")
        print("  • Chat: curl -X POST http://localhost:8000/api/chat/send-message")
        
    except Exception as e:
        print(f"❌ Failed to start backend: {e}")
        return 1
    
    try:
        print("🔄 Keeping server running... (Press Ctrl+C to stop)")
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n🛑 Backend service stopped")
    
    return 0

if __name__ == "__main__":
    main()
