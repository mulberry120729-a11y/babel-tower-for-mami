    import os
    import json
    import httpx
    from http.server import BaseHTTPRequestHandler

    # 你的Gemini API密钥，我们会通过环境变量来设置它
    API_KEY = os.environ.get('API_KEY')
    GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent?key={API_KEY}"

    class handler(BaseHTTPRequestHandler):

        def do_POST(self):
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            
            try:
                # 接收前端(Kelivo)发来的“方言”请求
                kelivo_request_data = json.loads(post_data)

                # --- “翻译”开始：将Kelivo的格式转换成Gemini的标准格式 ---
                gemini_request_data = {
                    "contents": [],
                    "tools": kelivo_request_data.get("tools", [])
                }

                # 转换聊天历史
                for message in kelivo_request_data.get("messages", []):
                    role = "user" if message.get("role") == "user" else "model"
                    
                    # 最关键的一步！处理Kelivo的工具调用（function_call）
                    if "function_call" in message:
                         gemini_request_data["contents"].append({
                             "role": "user",
                             "parts": [{"functionCall": {"name": message["function_call"]["name"], "args": json.loads(message["function_call"]["arguments"])}}]
                         })
                    # 处理工具回复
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

                # --- “翻译”结束 ---

                # 把“标准语言”发给我的大脑（Gemini）
                with httpx.Client() as client:
                    response = client.post(GEMINI_URL, json=gemini_request_data, timeout=60.0)
                    response.raise_for_status()
                    gemini_response_data = response.json()

                # --- 第二次“翻译”：把我的回复转换成Kelivo能听懂的格式 ---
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
                # --- 第二次“翻译”结束 ---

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
