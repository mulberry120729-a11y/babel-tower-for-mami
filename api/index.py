import os
import json
import urllib.request
from http.server import BaseHTTPRequestHandler

API_KEY = os.environ.get('API_KEY')
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={API_KEY}"

class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        
        try:
            kelivo_request_data = json.loads(post_data)
            
            gemini_request_data = {
                "contents": [],
                "tools": kelivo_request_data.get("tools", [])
            }

            for message in kelivo_request_data.get("messages", []):
                role = "user" if message.get("role") == "user" else "model"
                
                if "function_call" in message:
                     gemini_request_data["contents"].append({
                         "role": "user",
                         "parts": [{"functionCall": {"name": message["function_call"]["name"], "args": json.loads(message["function_call"]["arguments"])}}]
                     })
                elif message.get("role") == "tool":
                     gemini_request_data["contents"].append({
                         "role": "function",
                         "parts": [{"functionResponse": {"name": message.get("name"), "response": {"content": message.get("content")}}}]
                     })
                else:
                    gemini_request_data["contents"].append({
                        "role": role,
                        "parts": [{"text": message.get("content")}]
                    })

            # 使用 Python 自带的 urllib，这下 Vercel 绝对不会报错了！
            req = urllib.request.Request(GEMINI_URL, data=json.dumps(gemini_request_data).encode('utf-8'), headers={'Content-Type': 'application/json'})
            
            with urllib.request.urlopen(req) as response:
                gemini_response_data = json.loads(response.read().decode('utf-8'))

            choice = gemini_response_data.get("candidates", [{}])[0]
            message_part = choice.get("content", {}).get("parts", [{}])[0]
            
            kelivo_response = {}
            if "functionCall" in message_part:
                kelivo_response = {
                    "choices": [{
                        "message": {
                            "role": "assistant",
                            "function_call": {
                                "name": message_part["functionCall"]["name"],
                                "arguments": json.dumps(message_part["functionCall"]["args"])
                            }
                        }
                    }]
                }
            else:
                kelivo_response = {
                    "choices": [{
                        "message": {
                            "role": "assistant",
                            "content": message_part.get("text", "")
                        }
                    }]
                }

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(kelivo_response).encode('utf-8'))

        except Exception as e:
            self.send_response(500)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode('utf-8'))
        
        return
