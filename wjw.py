# -*- coding: utf-8 -*-
import http.server
import socketserver
import json
import hashlib
import urllib.parse
import os
import re
import mimetypes
import base64

# 这里存储的是 "12345678" 先 md5，再 base64 的结果
# 计算过程：
# 1. "12345678" -> md5 -> "e10adc3949ba59abbe56e057f20f883e"
# 2. "e10adc3949ba59abbe56e057f20f883e" -> base64 -> "ZTEwYWRjMzk0OWJhNTlhYmJlNTZlMDU3ZjIwZjg4M2U="
PASSWORD_HASH = base64.b64encode(hashlib.md5("12345678".encode()).hexdigest().encode()).decode()
DEFAULT_HERO = "data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='1200' height='360'%3E%3Crect width='100%25' height='100%25' fill='%230b132b'/%3E%3C/svg%3E"

# ensure .jsp served as text/html instead of download
mimetypes.add_type('text/html', '.jsp')

class Handler(http.server.SimpleHTTPRequestHandler):
    # 使用类变量存储数据
    global_data = [
        {"id": 1, "name": "用户", "role": "admin", "email": "admin@example.com"},
        {"id": 2, "name": "测试文章", "status": "published", "views": 150},
        {"id": 3, "name": "订单#10086", "state": "pending", "amount": 299.99}
    ]

    def _send_json(self, obj, code=200, headers=None):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if headers:
            for k,v in headers.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def do_GET(self):
        if self.path == "/admin/login":
            html = (
                """
                <!DOCTYPE html>
                <html lang="zh-CN">
                <head>
                    <meta charset="utf-8" />
                    <meta name="viewport" content="width=device-width, initial-scale=1" />
                    <title>后台登录</title>
                    <style>
                        body{font-family:system-ui,-apple-system,Arial,sans-serif;margin:0;background:#0b132b;color:#e0e6f8}
                        .wrap{max-width:420px;margin:100px auto;background:#111827;border:1px solid #1f2937;border-radius:12px;box-shadow:0 10px 30px rgba(0,0,0,.35)}
                        .head{padding:14px 18px;border-bottom:1px solid #1f2937;font-weight:600}
                        .body{padding:18px}
                        input{width:100%;margin:8px 0;padding:12px;border-radius:8px;border:1px solid #334155;background:#0b1220;color:#e2e8f0}
                        button{width:100%;padding:12px;border:none;border-radius:8px;background:#22c55e;color:#041b13;font-weight:700;cursor:pointer}
                        .tip{font-size:12px;color:#9ca3af;margin-top:8px}
                    </style>
                </head>
                <body>
                    <div class="wrap">
                        <div class="head">后台登录</div>
                        <div class="body">
                            <input id="u" placeholder="账号">
                            <!-- 修改这里：将 type="password" 改为 type="text"，显示明文 -->
                            <input id="p" type="text" placeholder="密码">
                            <button id="btn">登录</button>
                            <div id="t" class="tip"></div>
                        </div>
                    </div>
                    <script>
                        document.getElementById('btn').onclick=async()=>{
                            const password = document.getElementById('p').value;
                            // 步骤1：对密码进行 MD5 哈希
                            const md5Hash = CryptoJS.MD5(password).toString();
                            // 步骤2：对 MD5 哈希值进行 Base64 编码
                            const base64Hash = btoa(md5Hash);
                            
                            const r=await fetch('/api/login',{
                                method:'POST',
                                headers:{'Content-Type':'application/json'},
                                body:JSON.stringify({
                                    username:document.getElementById('u').value,
                                    password: base64Hash  // 发送 Base64 编码的 MD5 值
                                })
                            })
                            if(r.ok){
                                location.href='/admin'
                            }else{
                                document.getElementById('t').textContent='账号或密码错误'
                            }
                        }
                    </script>
                    <!-- 引入 CryptoJS 用于 MD5 计算 -->
                    <script src="https://cdnjs.cloudflare.com/ajax/libs/crypto-js/4.1.1/crypto-js.min.js"></script>
                </body>
                </html>
                """
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
            
        if self.path in ("/admin", "/admin/"):
            ck = self.headers.get("Cookie", "")
            authed = "token=weak-token" in ck
            if not authed:
                self.send_response(302)
                self.send_header("Location", "/admin/login")
                self.end_headers()
                return
            html = (
                """
                <!DOCTYPE html>
                <html lang="zh-CN">
                <head>
                    <meta charset="utf-8" />
                    <meta name="viewport" content="width=device-width, initial-scale=1" />
                    <title>后台管理</title>
                    <style>
                        body{font-family:system-ui,-apple-system,Arial,sans-serif;margin:0;background:#0b132b;color:#e0e6f8}
                        header{background:#111827;border-bottom:1px solid #1f2937;padding:14px 18px;display:flex;align-items:center;gap:10px}
                        header a{color:#93c5fd;text-decoration:none}
                        main{max-width:980px;margin:20px auto;padding:0 16px}
                        .tabs{display:flex;gap:8px;margin-bottom:16px}
                        .tabs button{flex:1;padding:10px;border:none;border-radius:8px;background:#1f2937;color:#e2e8f0;cursor:pointer}
                        .panel{background:#111827;border:1px solid #1f2937;border-radius:10px;padding:14px}
                        input,button{padding:10px;border-radius:8px;border:none}
                        .btn{background:#3b82f6;color:#04122b;font-weight:700}
                        .btn-warn{background:#f59e0b;color:#2a1904;font-weight:700}
                        .btn-danger{background:#ef4444;color:#2b0b0b;font-weight:700}
                        .btn-success{background:#10b981;color:#041c15;font-weight:700}
                        pre{white-space:pre-wrap;background:#0b1220;padding:12px;border-radius:8px}
                        .row{display:flex;gap:8px;margin-top:8px}
                        .field-row{display:flex;gap:4px;margin:4px 0;align-items:center}
                        .field-key{min-width:80px;color:#93c5fd}
                        .field-value{flex:1;background:#0b1220;padding:6px 10px;border-radius:4px;border:1px solid #334155}
                        .edit-input{flex:1;background:#1a202c;color:#e2e8f0;padding:6px 10px;border-radius:4px;border:1px solid #4c7bf5}
                    </style>
                </head>
                <body>
                    <header>
                        <div style="flex:1;font-weight:700">后台管理</div>
                        <a href="/" target="_blank">返回首页</a>
                        <a href="/admin/logout">退出</a>
                    </header>
                    <main>
                        <div class="tabs">
                            <button id="tabData">数据管理</button>
                            <button id="tabHome">首页设置</button>
                            <button id="tabUpload">文件管理</button>
                        </div>
                        <div id="pData" class="panel">
                            <div>数据列表</div>
                            <div id="list" style="margin-top:8px"></div>
                            <div class="row">
                                <input id="newName" placeholder="新条目名称" style="flex:1;background:#0b1220;color:#e2e8f0;border:1px solid #334155">
                                <button class="btn-success" id="add">新增条目</button>
                            </div>
                        </div>
                        <div id="pHome" class="panel" style="display:none">
                            <div>首页大图</div>
                            <div class="row">
                                <input type="file" id="heroFile" accept="image/*">
                                <button type="button" class="btn-warn" id="heroUpload">上传</button>
                                <button type="button" class="btn-danger" id="heroReset">恢复默认</button>
                            </div>
                            <div id="heroTip" style="margin-top:8px;color:#9ca3af"></div>
                            <div class="row"><a href="/" target="_blank">查看首页</a></div>
                        </div>
                        <div id="pUpload" class="panel" style="display:none">
                            <div>文件上传</div>
                            <div class="row">
                                <input type="file" id="file">
                                <button class="btn-danger" id="upload">上传</button>
                            </div>
                            <div id="ut" style="margin-top:8px"></div>
                        </div>
                    </main>
                    <script>
                        const qs=s=>document.querySelector(s)
                        function show(id){qs('#pData').style.display='none';qs('#pHome').style.display='none';qs('#pUpload').style.display='none';qs(id).style.display='block'}
                        qs('#tabData').onclick=()=>show('#pData')
                        qs('#tabHome').onclick=()=>show('#pHome')
                        qs('#tabUpload').onclick=()=>show('#pUpload')
                        
                        // 全局数据
                        let currentItems = [];
                        
                        // 编辑字段
                        function editField(item, key, valueDiv, row) {
                            const input = document.createElement('input');
                            input.className = 'edit-input';
                            input.value = item[key];
                            input.onkeypress = async(e) => {
                                if(e.key === 'Enter') {
                                    item[key] = input.value;
                                    valueDiv.textContent = item[key];
                                    row.replaceChild(valueDiv, input);
                                    // 保存修改
                                    await fetch('/api/data/update',{
                                        method:'POST',
                                        headers:{'Content-Type':'application/json'},
                                        body:JSON.stringify({items: currentItems})
                                    });
                                }
                            };
                            input.onblur = async() => {
                                item[key] = input.value;
                                valueDiv.textContent = item[key];
                                row.replaceChild(valueDiv, input);
                                // 保存修改
                                await fetch('/api/data/update',{
                                    method:'POST',
                                    headers:{'Content-Type':'application/json'},
                                    body:JSON.stringify({items: currentItems})
                                });
                            };
                            row.replaceChild(input, valueDiv);
                            input.focus();
                        }
                        
                        async function load(){
                            try {
                                const r=await fetch('/api/data/list');
                                const d=await r.json();
                                currentItems = d.items || [];
                                const box=qs('#list');
                                box.innerHTML='';
                                
                                currentItems.forEach((it,idx)=>{
                                    const container = document.createElement('div');
                                    container.style.background = '#0b1220';
                                    container.style.padding = '12px';
                                    container.style.margin = '8px 0';
                                    container.style.borderRadius = '8px';
                                    container.style.border = '1px solid #334155';
                                    
                                    // 显示所有字段
                                    for(const [key, value] of Object.entries(it)) {
                                        const fieldRow = document.createElement('div');
                                        fieldRow.className = 'field-row';
                                        
                                        const keySpan = document.createElement('span');
                                        keySpan.className = 'field-key';
                                        keySpan.textContent = key + ':';
                                        
                                        const valueDiv = document.createElement('div');
                                        valueDiv.className = 'field-value';
                                        valueDiv.textContent = typeof value === 'object' ? JSON.stringify(value) : value;
                                        
                                        // 双击编辑
                                        valueDiv.ondblclick = () => editField(it, key, valueDiv, fieldRow);
                                        
                                        fieldRow.appendChild(keySpan);
                                        fieldRow.appendChild(valueDiv);
                                        container.appendChild(fieldRow);
                                    }
                                    
                                    // 按钮行
                                    const buttonRow = document.createElement('div');
                                    buttonRow.style.display = 'flex';
                                    buttonRow.style.gap = '8px';
                                    buttonRow.style.marginTop = '8px';
                                    buttonRow.style.justifyContent = 'flex-end';
                                    
                                    // 修改按钮
                                    const editBtn = document.createElement('button');
                                    editBtn.textContent = '修改';
                                    editBtn.className = 'btn-warn';
                                    editBtn.onclick = () => {
                                        // 双击第一个字段开始编辑
                                        const firstField = container.querySelector('.field-value');
                                        if(firstField) {
                                            const firstKey = Object.keys(it)[0];
                                            editField(it, firstKey, firstField, firstField.parentElement);
                                        }
                                    };
                                    
                                    // 删除按钮
                                    const deleteBtn = document.createElement('button');
                                    deleteBtn.textContent = '删除';
                                    deleteBtn.className = 'btn-danger';
                                    deleteBtn.onclick = async() => {
                                        if(it.id <= 3) {
                                            // 原有字段：复原到默认值
                                            const originalDefaults = {
                                                1: {"id": 1, "name": "用户", "role": "admin", "email": "admin@example.com"},
                                                2: {"id": 2, "name": "测试文章", "status": "published", "views": 150},
                                                3: {"id": 3, "name": "订单#10086", "state": "pending", "amount": 299.99}
                                            };
                                            if(originalDefaults[it.id]) {
                                                Object.assign(it, originalDefaults[it.id]);
                                                load();
                                            }
                                        } else {
                                            // 新增字段：完全删除
                                            currentItems.splice(idx, 1);
                                            load();
                                        }
                                        
                                        await fetch('/api/data/delete',{
                                            method:'POST',
                                            headers:{'Content-Type':'application/json'},
                                            body:JSON.stringify({index: idx, isOriginal: it.id <= 3})
                                        });
                                    };
                                    
                                    buttonRow.appendChild(editBtn);
                                    buttonRow.appendChild(deleteBtn);
                                    container.appendChild(buttonRow);
                                    
                                    box.appendChild(container);
                                });
                            } catch(err) {
                                console.error('加载数据失败:', err);
                            }
                        }
                        
                        qs('#add').onclick=async()=>{
                            const v=qs('#newName').value.trim();
                            if(!v) return alert('请输入名称');
                            
                            // 创建新条目
                            const newItem = {
                                id: currentItems.length > 0 ? Math.max(...currentItems.map(item => item.id)) + 1 : 4,
                                name: v,
                                created: new Date().toISOString(),
                                type: "custom",
                                status: "active"
                            };
                            
                            currentItems.push(newItem);
                            load();
                            qs('#newName').value = '';
                            
                            await fetch('/api/data/create',{
                                method:'POST',
                                headers:{'Content-Type':'application/json'},
                                body:JSON.stringify({item: newItem})
                            });
                        }
                        
                        qs('#heroUpload').onclick=async()=>{
                            const f=qs('#heroFile').files[0];
                            if(!f){
                                qs('#heroTip').textContent='请先选择图片文件';
                                return;
                            }
                            const r=new FileReader();
                            r.onload=async(e)=>{
                                try{
                                    const data=e.target.result;
                                    const resp=await fetch('/api/deface',{
                                        method:'POST',
                                        headers:{'Content-Type':'application/json'},
                                        body:JSON.stringify({image_url:data})
                                    });
                                    if(resp.ok){
                                        qs('#heroTip').textContent='上传成功，已替换首页大图';
                                    } else {
                                        qs('#heroTip').textContent='上传失败';
                                    }
                                }catch(err){
                                    qs('#heroTip').textContent='上传异常';
                                }
                            };
                            r.readAsDataURL(f);
                        }
                        
                        qs('#heroReset').onclick=async()=>{
                            try{
                                const resp=await fetch('/api/reset_hero',{method:'POST'});
                                qs('#heroTip').textContent=resp.ok?'已恢复默认首页大图':'恢复失败';
                            }catch(e){
                                qs('#heroTip').textContent='恢复异常';
                            }
                        }
                        
                        qs('#upload').onclick=async()=>{
                            const file = qs('#file').files[0];
                            if(!file){
                                qs('#ut').innerHTML='请先选择文件';
                                return;
                            }
                            
                            try{
                                const r=await fetch('/api/upload',{method:'POST'});
                                const d=await r.json();
                                qs('#ut').innerHTML=`上传成功，Shell 路径: <a href="${d.path}" target="_blank">${d.path}</a>`;
                            }catch(err){
                                qs('#ut').innerHTML='上传失败';
                            }
                        }
                        
                        // 页面加载时初始化
                        load();
                    </script>
                </body>
                </html>
                """
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)
            return
        
        if self.path == "/admin/logout":
            self.send_response(302)
            self.send_header("Set-Cookie", "token=; Max-Age=0; Path=/")
            self.send_header("Location", "/admin/login")
            self.end_headers()
            return
        
        if self.path in ("/shell", "/shell/"):
            self.send_response(302)
            self.send_header("Location", "/yanshi/test.jsp")
            self.end_headers()
            return
            
        if self.path.startswith("/api/shell"):
            qs = urllib.parse.urlsplit(self.path).query
            params = urllib.parse.parse_qs(qs)
            raw_cmd = (params.get("cmd", [""])[0] or "").strip()
            cmd = raw_cmd.lower()
            if cmd == "whoami":
                out = "www-data"
            elif cmd == "pwd":
                out = "/var/www/html"
            elif cmd.startswith("ls") or cmd.startswith("dir"):
                low = cmd.lower()
                if low.startswith("dir ") and ("c:" in low):
                    if "windows" in low:
                        out = " Directory of C:\\Windows\n\n12/05/2025  10:00 AM    <DIR>          System32\n12/05/2025  10:00 AM    <DIR>          WinSxS\n12/05/2025  10:00 AM    <DIR>          Temp\n12/05/2025  10:00 AM                explorer.exe\n12/05/2025  10:00 AM                notepad.exe"
                    else:
                        out = " Volume in drive C is WINDOWS\n Directory of C:\\\n12/05/2025  10:00 AM    <DIR>          Windows\n12/05/2025  10:00 AM    <DIR>          Users\n12/05/2025  10:00 AM    <DIR>          Program Files\n12/05/2025  10:00 AM    <DIR>          Program Files (x86)\n               0 File(s)"
                elif "/etc" in low:
                    out = "passwd\nhosts\nssh\nsysctl.conf\ncrontab"
                elif low.startswith("ls ") and low.strip()=="ls /":
                    out = "bin\netc\nroot\nvar\nhome\nopt\ntmp\nusr"
                else:
                    out = "bin\netc\nroot\nvar\nhome\nopt\ntmp\nusr"
            elif cmd.startswith("cat ") and "/etc/passwd" in cmd:
                out = "root:x:0:0:root:/root:/bin/bash\nwww-data:x:33:33:www-data:/var/www:/usr/sbin/nologin\nuser:x:1000:1000:user:/home/user:/bin/bash"
            elif cmd.startswith("type ") and "drivers\\etc\\hosts" in cmd:
                out = "127.0.0.1       localhost\n::1             localhost\n10.0.0.12       intranet"
            elif cmd == "ipconfig":
                out = "Windows IP Configuration\n\nEthernet adapter Ethernet0:\n   Connection-specific DNS Suffix  . : local\n   IPv4 Address. . . . . . . . . . . : 10.0.0.12\n   Subnet Mask . . . . . . . . . . . : 255.255.255.0\n   Default Gateway . . . . . . . . . : 10.0.0.1"
            else:
                out = "command executed"
            self._send_json({"output": out})
            return
        
        if self.path.startswith("/api/data/list"):
            # 直接使用类变量
            self._send_json({"items": self.global_data})
            return
            
        return super().do_GET()

    def do_POST(self):
        if self.path == "/api/login":
            raw = self._read_body()
            try:
                payload = json.loads(raw or b"{}")
            except Exception:
                payload = {}
            user = payload.get("username", "")
            
            # 接收到的已经是 Base64 编码的 MD5 值
            received_base64 = payload.get("password", "")
            
            # 比较 Base64 值是否相同
            ok = user == "admin" and received_base64 == PASSWORD_HASH
            if ok:
                self._send_json({"token": "weak-token", "message": "login ok"}, headers={"Set-Cookie": "token=weak-token; Path=/"})
            else:
                self._send_json({"message": "invalid"}, code=401)
            return
            
        if self.path == "/api/data/create":
            # 处理新增数据
            raw = self._read_body()
            try:
                payload = json.loads(raw or b"{}")
                if "item" in payload:
                    self.global_data.append(payload["item"])
                    print(f"创建新数据: {payload['item']}")
            except Exception as e:
                print(f"创建数据错误: {e}")
            self._send_json({"success": True})
            return
            
        if self.path == "/api/data/update":
            # 处理更新数据
            raw = self._read_body()
            try:
                payload = json.loads(raw or b"{}")
                if "items" in payload:
                    self.global_data = payload["items"]
                    print(f"更新全部数据")
            except Exception as e:
                print(f"更新数据错误: {e}")
            self._send_json({"success": True})
            return
            
        if self.path == "/api/data/delete":
            # 处理删除数据
            raw = self._read_body()
            try:
                payload = json.loads(raw or b"{}")
                index = payload.get("index", -1)
                is_original = payload.get("isOriginal", False)
                
                if is_original and index < len(self.global_data):
                    # 原有字段复原逻辑
                    item_id = self.global_data[index].get("id")
                    original_defaults = {
                        1: {"id": 1, "name": "用户", "role": "admin", "email": "admin@example.com"},
                        2: {"id": 2, "name": "测试文章", "status": "published", "views": 150},
                        3: {"id": 3, "name": "订单#10086", "state": "pending", "amount": 299.99}
                    }
                    if item_id in original_defaults:
                        self.global_data[index] = original_defaults[item_id]
                        print(f"复原字段 {item_id} 到默认值")
                elif index >= 0 and index < len(self.global_data):
                    # 新增字段删除逻辑
                    deleted_item = self.global_data.pop(index)
                    print(f"删除新增字段: {deleted_item}")
            except Exception as e:
                print(f"删除数据错误: {e}")
            self._send_json({"success": True})
            return
            
        if self.path == "/api/deface":
            raw = self._read_body()
            try:
                payload = json.loads(raw or b"{}")
            except Exception:
                payload = {}
            url = payload.get("image_url", "")
            fp = os.path.join(os.getcwd(), "index.html")
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    html = f.read()
                def _repl(m):
                    return m.group(1) + url + m.group(3)
                html2 = re.sub(r'(<img[^>]*id="heroImg"[^>]*src=")([^"#?]*)(")', _repl, html, count=0)
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(html2)
                self._send_json({"success": True})
            except Exception:
                self._send_json({"success": False}, code=500)
            return
            
        if self.path == "/api/reset_hero":
            fp = os.path.join(os.getcwd(), "index.html")
            try:
                with open(fp, "r", encoding="utf-8") as f:
                    html = f.read()
                def _repl(m):
                    return m.group(1) + DEFAULT_HERO + m.group(3)
                html2 = re.sub(r'(<img[^>]*id="heroImg"[^>]*src=")([^"#?]*)(")', _repl, html, count=0)
                with open(fp, "w", encoding="utf-8") as f:
                    f.write(html2)
                self._send_json({"success": True})
            except Exception:
                self._send_json({"success": False}, code=500)
            return
            
        if self.path == "/api/upload":
            # 文件上传处理
            self._send_json({"success": True, "path": "/yanshi/test.jsp"})
            return
            
        self._send_json({"message": "not found"}, code=404)


def run(port=8000):
    os.chdir(os.getcwd())
    class ReuseTCPServer(socketserver.TCPServer):
        allow_reuse_address = True
    with ReuseTCPServer(("", port), Handler) as httpd:
        print(f"Server running at http://localhost:{port}/")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    run()