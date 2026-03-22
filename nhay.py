import subprocess
import sys
import os
import re
import time
import threading
import requests
import gc
import random
import uuid
import ssl
import json
import base64
from datetime import datetime
import warnings

warnings.filterwarnings("ignore")

def install_packages():
    packages = ['paho-mqtt', 'psutil', 'requests', 'pyfiglet', 'termcolor', 'beautifulsoup4']
    for package in packages:
        try:
            __import__(package.replace('-', '_'))
        except ImportError:
            print(f"Dang cai dat {package}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install", package])

install_packages()

import paho.mqtt.client as mqtt
import psutil
from termcolor import colored
from bs4 import BeautifulSoup

running = True
tasks = []
task_counter = 0
current_delay = 1.0
simulate_typing = True
idbox_list = ""
message_content = ""
selected_members_for_tag = []

COLOR_ERROR = '\033[91m'
COLOR_SUCCESS = '\033[92m'
COLOR_WARNING = '\033[93m'
COLOR_INFO = '\033[94m'
COLOR_RESET = '\033[0m'

# Danh sách User-Agent đa dạng
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.144 Mobile Safari/537.36"
]

def get_random_user_agent():
    return random.choice(USER_AGENTS)

def get_uid(cookie):
    try:
        return re.search(r'c_user=(\d+)', cookie).group(1)
    except:
        return '0'

def get_fb_dtsg_jazoest(cookie, target_id):
    """Lấy fb_dtsg và jazoest từ Facebook"""
    try:
        headers = {
            'User-Agent': get_random_user_agent(),
            'Cookie': cookie
        }
        response = requests.get(
            f'https://mbasic.facebook.com/privacy/touch/block/confirm/?bid={target_id}',
            headers=headers
        ).text
        fb_dtsg = re.search('name="fb_dtsg" value="([^"]+)"', response).group(1)
        jazoest = re.search('name="jazoest" value="([^"]+)"', response).group(1)
        return fb_dtsg, jazoest
    except:
        return None, None

def get_thread_list(cookie, limit=100):
    """Lấy danh sách các nhóm chat"""
    try:
        uid = get_uid(cookie)
        fb_dtsg, jazoest = get_fb_dtsg_jazoest(cookie, uid)
        form_data = {
            "av": uid, "__user": uid, "fb_dtsg": fb_dtsg, "jazoest": jazoest,
            "__a": "1", "__req": "1b", "__rev": "1015919737", "__comet_req": "15",
            "__spin_r": "999999999", "__spin_b": "trunk", "__spin_t": str(int(time.time())),
            "queries": json.dumps({
                "o0": {
                    "doc_id": "3336396659757871",
                    "query_params": {
                        "limit": limit, "before": None,
                        "tags": ["INBOX"],
                        "includeDeliveryReceipts": False,
                        "includeSeqID": True
                    }
                }
            })
        }
        headers = {
            "Cookie": cookie,
            "User-Agent": get_random_user_agent(),
            "Content-Type": "application/x-www-form-urlencoded"
        }
        res = requests.post("https://www.facebook.com/api/graphqlbatch/", data=form_data, headers=headers)
        data = json.loads(res.text.split('{"successful_results"')[0])
        threads = data["o0"]["data"]["viewer"]["message_threads"]["nodes"]
        return [{"thread_id": t["thread_key"]["thread_fbid"], "thread_name": t.get("name", "Không tên")} for t in threads if t.get("thread_key")]
    except Exception as e:
        print(f"Lỗi lấy danh sách nhóm: {e}")
        return []

def get_group_members(cookie, thread_id):
    """Lấy danh sách thành viên nhóm"""
    try:
        uid = get_uid(cookie)
        fb_dtsg, jazoest = get_fb_dtsg_jazoest(cookie, uid)
        
        form_data = {
            "av": uid,
            "__user": uid,
            "fb_dtsg": fb_dtsg,
            "jazoest": jazoest,
            "__a": "1",
            "__req": "1b",
            "__rev": "1015919737",
            "__comet_req": "15",
            "queries": json.dumps({
                "o0": {
                    "doc_id": "3449967031715030",
                    "query_params": {
                        "id": thread_id,
                        "message_limit": 0,
                        "load_messages": False,
                        "load_read_receipts": False,
                        "before": None,
                    }
                }
            })
        }
        
        headers = {
            "Cookie": cookie,
            "User-Agent": get_random_user_agent(),
            "Content-Type": "application/x-www-form-urlencoded"
        }
        
        response = requests.post("https://www.facebook.com/api/graphqlbatch/", data=form_data, headers=headers)
        response_text = response.text
        
        data = None
        if response_text.startswith('{"'):
            try:
                data = json.loads(response_text)
            except:
                pass
        
        if not data and response_text.startswith('for (;;);'):
            try:
                clean_text = response_text[9:]
                data = json.loads(clean_text)
            except:
                pass
        
        if not data:
            try:
                lines = response_text.split('\n')
                for line in lines:
                    line = line.strip()
                    if line and line.startswith('{'):
                        try:
                            data = json.loads(line)
                            break
                        except:
                            continue
            except:
                pass
        
        if not data:
            return None, []
        
        thread_data = data.get("o0", {}).get("data", {}).get("message_thread", {})
        
        if not thread_data:
            return None, []
            
        thread_name = thread_data.get("name", "Không tên")
        participants = thread_data.get("all_participants", {}).get("edges", [])
        
        members = []
        for participant in participants:
            user = participant.get("node", {}).get("messaging_actor", {})
            member_info = {
                "uid": user.get("id", ""),
                "name": user.get("name", "Không rõ"),
                "first_name": user.get("short_name", ""),
                "username": user.get("username", ""),
                "is_friend": user.get("is_viewer_friend", False),
                "type": user.get("__typename", "")
            }
            members.append(member_info)
            
        return thread_name, members
        
    except Exception as e:
        print(f"Lỗi lấy thành viên nhóm: {e}")
        return None, []

def generate_client_id():
    return f"mqttwsclient_{uuid.uuid4().hex[:8]}"

def generate_session_id():
    return str(int(time.time() * 1000))

def json_minimal(obj):
    return json.dumps(obj, separators=(',', ':'))

def parse_cookie_string(cookie_str):
    cookies = {}
    for item in cookie_str.split(';'):
        item = item.strip()
        if '=' in item:
            key, value = item.split('=', 1)
            cookies[key] = value
    return cookies

def get_uptime(start_time):
    elapsed = (datetime.now() - start_time).total_seconds()
    hours, rem = divmod(int(elapsed), 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"

def clear():
    os.system('cls' if os.name == 'nt' else 'clear')

def get_token(cookie):
    parts = cookie.split(';')
    c_user = None
    xs = None
    
    for part in parts:
        part = part.strip()
        if part.startswith('c_user='):
            c_user = part.split('=')[1]
        elif part.startswith('xs='):
            xs = part.split('=')[1]
    
    return f"{c_user}|{xs}" if c_user and xs else cookie

def scan_groups_and_members(cookie):
    """Quét nhóm và thành viên tự động"""
    print(f"\n{COLOR_INFO}[*] Đang quét danh sách nhóm chat...{COLOR_RESET}")
    threads = get_thread_list(cookie)
    
    if not threads:
        print(f"{COLOR_ERROR}[!] Không tìm thấy nhóm chat nào{COLOR_RESET}")
        return None, None, None
    
    print(f"\n{COLOR_SUCCESS}[✓] Tìm thấy {len(threads)} nhóm chat{COLOR_RESET}")
    print("\n" + "="*70)
    print("DANH SÁCH NHÓM CHAT:")
    for i, thread in enumerate(threads, 1):
        print(f"{i}. {thread['thread_name']} (ID: {thread['thread_id']})")
    print("="*70)
    
    # Chọn nhóm
    choice = input(f"\n{COLOR_INFO}[+] Chọn nhóm chat (nhập số thứ tự, cách nhau bằng dấu ',' hoặc 'all'):{COLOR_RESET}\n> ").strip()
    
    selected_threads = []
    if choice.lower() == 'all':
        selected_threads = threads
    else:
        try:
            choices = [int(x.strip()) - 1 for x in choice.split(',')]
            for ch in choices:
                if 0 <= ch < len(threads):
                    selected_threads.append(threads[ch])
        except:
            print(f"{COLOR_ERROR}[!] Lựa chọn không hợp lệ{COLOR_RESET}")
            return None, None, None
    
    if not selected_threads:
        print(f"{COLOR_ERROR}[!] Không có nhóm nào được chọn{COLOR_RESET}")
        return None, None, None
    
    # Quét thành viên từ các nhóm đã chọn
    all_members = []
    member_dict = {}  # Dùng để loại bỏ trùng lặp
    
    for thread in selected_threads:
        print(f"\n{COLOR_INFO}[*] Đang quét thành viên nhóm: {thread['thread_name']}{COLOR_RESET}")
        group_name, members = get_group_members(cookie, thread['thread_id'])
        
        if members:
            for member in members:
                if member['uid'] not in member_dict and member['uid'] != get_uid(cookie):
                    member_dict[member['uid']] = member
                    all_members.append(member)
            print(f"{COLOR_SUCCESS}[✓] Tìm thấy {len(members)} thành viên trong nhóm{COLOR_RESET}")
        else:
            print(f"{COLOR_WARNING}[!] Không thể lấy thành viên nhóm {thread['thread_name']}{COLOR_RESET}")
    
    if not all_members:
        print(f"{COLOR_ERROR}[!] Không tìm thấy thành viên nào{COLOR_RESET}")
        return None, None, None
    
    return selected_threads[0], all_members, member_dict

def select_members_to_tag(members):
    """Chọn thành viên để tag"""
    print(f"\n{'='*70}")
    print(f"DANH SÁCH THÀNH VIÊN ({len(members)} người):")
    print(f"{'='*70}")
    
    # Hiển thị danh sách thành viên
    for i, member in enumerate(members, 1):
        friend_status = "✓" if member.get('is_friend', False) else "✗"
        print(f"{i}. {member['name']} ({member['first_name']}) - UID: {member['uid']} [{friend_status}]")
    
    print(f"{'='*70}")
    
    choice = input(f"\n{COLOR_INFO}[+] Chọn thành viên để tag (nhập số thứ tự cách nhau bằng dấu ',' hoặc 'all'):{COLOR_RESET}\n> ").strip()
    
    selected = []
    if choice.lower() == 'all':
        selected = members
    else:
        try:
            choices = [int(x.strip()) - 1 for x in choice.split(',')]
            for ch in choices:
                if 0 <= ch < len(members):
                    selected.append(members[ch])
        except:
            print(f"{COLOR_ERROR}[!] Lựa chọn không hợp lệ{COLOR_RESET}")
            return []
    
    return selected

class FacebookTypingMQTT:
    def __init__(self, cookies, options=None):
        self.cookies = cookies
        self.user_agent = get_random_user_agent()
        self.ctx = self.create_context(cookies, options)
        self.mqtt_client = None
        self.connected = False
        self.ws_req_number = 0
        
    def create_context(self, cookies, options=None):
        if options is None:
            options = {
                "user_agent": self.user_agent,
                "online": True,
                "self_listen": False,
                "listen_events": True,
                "update_presence": False,
            }
        
        user_id = None
        cookie_dict = parse_cookie_string(cookies)
        if "c_user" in cookie_dict:
            user_id = cookie_dict["c_user"]
        
        ctx = {
            "cookieFacebook": cookies,
            "user_id": user_id,
            "options": options,
            "first_listen": True,
            "last_seq_id": None,
            "sync_token": None,
            "mqtt_endpoint": None,
            "region": None,
            "logged_in": True,
            "req_callbacks": {},
            "callback": None,
            "api": None,
            "mqtt_client": None,
        }
        return ctx
    
    def get_thread_info(self, thread_id):
        try:
            is_group = thread_id != self.ctx["user_id"]
            return {"isGroup": is_group, "threadInfo": None}
        except Exception:
            return {"isGroup": thread_id != self.ctx["user_id"], "threadInfo": None}
    
    def connect(self):
        session_id = generate_session_id()
        chat_on = self.ctx["options"]["online"]
        foreground = False
        
        user = {
            "a": self.ctx["options"]["user_agent"],
            "u": self.ctx["user_id"],
            "s": session_id,
            "chat_on": chat_on,
            "fg": foreground,
            "d": generate_client_id(),
            "ct": "websocket",
            "aid": "219994525426954",
            "mqtt_sid": "",
            "cp": 3,
            "ecp": 10,
            "st": [],
            "pm": [],
            "dc": "",
            "no_auto_fg": True,
            "gas": None,
            "pack": [],
        }
        
        cookie_dict = parse_cookie_string(self.cookies)
        cookie_str = "; ".join([f"{k}={v}" for k, v in cookie_dict.items()])
        
        self.mqtt_client = mqtt.Client(
            client_id="mqttwsclient",
            clean_session=True,
            protocol=mqtt.MQTTv31,
            transport="websockets",
        )
        
        self.mqtt_client.tls_set(cert_reqs=ssl.CERT_NONE)
        self.mqtt_client.tls_insecure_set(True)
        self.mqtt_client.on_connect = self._on_connect
        self.mqtt_client.on_disconnect = self._on_disconnect
        self.mqtt_client.on_message = self._on_message
        self.mqtt_client.username_pw_set(username=json_minimal(user))
        
        websocket_key = base64.b64encode(os.urandom(16)).decode('utf-8')
        
        self.mqtt_client.ws_set_options(path="/chat", headers={
            "Cookie": cookie_str,
            "Origin": "https://www.facebook.com",
            "User-Agent": self.user_agent,
            "Referer": "https://www.facebook.com/",
            "Host": "edge-chat.facebook.com",
            "Accept": "*/*",
            "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Sec-WebSocket-Version": "13",
            "Sec-WebSocket-Key": websocket_key
        })
        
        try:
            self.mqtt_client.connect("edge-chat.facebook.com", 443, 60)
            self.mqtt_client.loop_start()
            
            timeout = 10
            start_time = time.time()
            while not self.connected and (time.time() - start_time) < timeout:
                time.sleep(0.1)
            
            if not self.connected:
                raise Exception("Failed to connect")
            return True
        except Exception as e:
            print(f"{COLOR_ERROR}Failed to connect: {e}{COLOR_RESET}")
            return False
    
    def _on_connect(self, client, userdata, flags, rc):
        self.connected = True
        topics = ["/ls_resp", "/thread_typing", "/orca_typing_notifications"]
        for topic in topics:
            client.subscribe(topic, qos=1)
        client.publish(topic="/ls_app_settings", payload=json_minimal({
            "ls_fdid": "", "ls_sv": "6928813347213944"
        }), qos=1, retain=False)
    
    def _on_disconnect(self, client, userdata, rc):
        self.connected = False
    
    def _on_message(self, client, userdata, msg):
        pass
    
    def send_typing_indicator(self, thread_id, is_typing, callback=None):
        if not self.connected or not self.mqtt_client:
            raise Exception('Not connected to MQTT')
        
        self.ws_req_number += 1
        
        try:
            thread_data = self.get_thread_info(thread_id)
            label = '3'
            is_group_thread = 1 if thread_data.get("isGroup", False) else 0
            attribution = 0
            
            task_payload = {
                "thread_key": thread_id,
                "is_group_thread": is_group_thread,
                "is_typing": 1 if is_typing else 0,
                "attribution": attribution,
            }
            
            content = {
                "app_id": '2220391788200892',
                "payload": json.dumps({
                    "label": label,
                    "payload": json.dumps(task_payload),
                    "version": '25393437286970779',
                }),
                "request_id": self.ws_req_number,
                "type": 4,
            }
            
            self.mqtt_client.publish(topic='/ls_req', payload=json.dumps(content), qos=1, retain=False)
            return True
        except Exception as e:
            raise Exception(f'Failed to send typing indicator: {str(e)}')
    
    def send_message_with_mention(self, message, thread_id, members_to_tag, fb_dtsg, jazoest):
        """Gửi tin nhắn với mention qua HTTP POST"""
        try:
            if not message or not thread_id:
                return False
            
            body = message
            profile_xmd = []
            
            # Thêm mention cho từng thành viên
            for member in members_to_tag:
                full_name = member['name'] if member['name'] != 'Không rõ' else member['first_name']
                tag_text = f"@{full_name}"
                tag_position = len(body)
                body += f" {tag_text}"
                
                profile_xmd.append({
                    'id': member['uid'],
                    'offset': tag_position + 1,
                    'length': len(tag_text),
                    'type': 'p'
                })
            
            timestamp = str(int(time.time() * 1000))
            
            data = {
                'thread_fbid': thread_id,
                'action_type': 'ma-type:user-generated-message',
                'body': body,
                'client': 'mercury',
                'author': f'fbid:{self.ctx["user_id"]}',
                'timestamp': timestamp,
                'offline_threading_id': timestamp,
                'message_id': timestamp,
                'source': 'source:chat:web',
                '__user': self.ctx["user_id"],
                '__a': '1',
                '__req': '1b',
                '__rev': '1015919737',
                'fb_dtsg': fb_dtsg,
                'jazoest': jazoest
            }
            
            for i, xmd in enumerate(profile_xmd):
                data[f'profile_xmd[{i}][id]'] = xmd['id']
                data[f'profile_xmd[{i}][offset]'] = str(xmd['offset'])
                data[f'profile_xmd[{i}][length]'] = str(xmd['length'])
                data[f'profile_xmd[{i}][type]'] = xmd['type']
            
            headers = {
                'Cookie': self.cookies,
                'User-Agent': self.user_agent,
                'Content-Type': 'application/x-www-form-urlencoded'
            }
            
            response = requests.post('https://www.facebook.com/messaging/send/', data=data, headers=headers)
            return response.status_code == 200
                
        except Exception as e:
            print(f"Lỗi gửi tin nhắn: {e}")
            return False
    
    def disconnect(self):
        if self.mqtt_client:
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()
            self.connected = False

class Task:
    def __init__(self, task_id, cookie, thread_id, members_to_tag, message, delay, typing_delay, fb_dtsg, jazoest):
        self.task_id = task_id
        self.cookie = cookie
        self.thread_id = thread_id
        self.members_to_tag = members_to_tag
        self.message = message
        self.delay = delay
        self.typing_delay = typing_delay
        self.fb_dtsg = fb_dtsg
        self.jazoest = jazoest
        self.running = True
        self.thread = None
        self.typing_client = None
        self.start_time = datetime.now()
        self.success = 0
        self.fail = 0
        self.user_agent = get_random_user_agent()
        
    def start(self):
        self.thread = threading.Thread(target=self.run)
        self.thread.daemon = True
        self.thread.start()
        
    def stop(self):
        self.running = False
        if self.typing_client:
            try:
                self.typing_client.disconnect()
            except:
                pass
    
    def run(self):
        try:
            self.typing_client = FacebookTypingMQTT(self.cookie)
            if not self.typing_client.connect():
                print(f"{COLOR_ERROR}Task {self.task_id}: Khong the ket noi{COLOR_RESET}")
                return
            
            while self.running:
                try:
                    current_delay = self.delay + random.uniform(-1, 1)
                    if current_delay < 0.5:
                        current_delay = 0.5
                    
                    # Gửi typing indicator
                    if simulate_typing:
                        try:
                            self.typing_client.send_typing_indicator(self.thread_id, True)
                            time.sleep(self.typing_delay)
                            self.typing_client.send_typing_indicator(self.thread_id, False)
                        except:
                            pass
                    
                    # Gửi tin nhắn với mention
                    success = self.typing_client.send_message_with_mention(
                        self.message, self.thread_id, self.members_to_tag, 
                        self.fb_dtsg, self.jazoest
                    )
                    
                    if success:
                        self.success += 1
                    else:
                        self.fail += 1
                    
                    uptime = get_uptime(self.start_time)
                    print(f"[Task {self.task_id}] | OK:{self.success} FAIL:{self.fail} | Uptime:{uptime}".ljust(100), end='\r')
                    
                    time.sleep(current_delay)
                    
                except Exception as e:
                    self.fail += 1
                    time.sleep(self.delay)
                    
        except Exception as e:
            print(f"{COLOR_ERROR}Task {self.task_id}: Loi - {e}{COLOR_RESET}")

def add_multiple_tasks():
    global tasks, task_counter, simulate_typing, message_content
    
    print("\n" + "="*50)
    print("THÊM NHIỀU TASK VỚI QUÉT ID TỰ ĐỘNG")
    print("="*50)
    
    # Nhập cookie để quét
    cookie = input("Nhap cookie de quet nhom va thanh vien: ").strip()
    if not cookie:
        print("Khong co cookie")
        return
    
    # Quét nhóm và thành viên
    selected_thread, members, member_dict = scan_groups_and_members(cookie)
    if not selected_thread or not members:
        return
    
    # Chọn thành viên để tag
    selected_members = select_members_to_tag(members)
    if not selected_members:
        print("Khong co thanh vien nao duoc chon de tag")
        return
    
    print(f"\n{COLOR_SUCCESS}[✓] Da chon {len(selected_members)} thanh vien de tag:{COLOR_RESET}")
    for member in selected_members[:10]:  # Hiển thị tối đa 10 người
        print(f"   - {member['name']} ({member['uid']})")
    if len(selected_members) > 10:
        print(f"   ... va {len(selected_members) - 10} nguoi khac")
    
    # Nhập file nội dung
    file_path = input("\nNhap file txt chua noi dung tin nhan: ").strip()
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            message_content = f.read().strip()
        if not message_content:
            print("File khong co noi dung")
            return
        print(f"Da doc noi dung tu file: {file_path}")
    except Exception as e:
        print(f"Loi doc file: {e}")
        return
    
    # Nhập delay
    try:
        delay_input = float(input("Nhap delay (giay): ").strip())
        delay = max(0.5, delay_input)
    except:
        delay = 15
        print(f"Su dung delay mac dinh: {delay}")
    
    # Nhập typing delay
    try:
        typing_input = float(input("Nhap delay typing (giay, mac dinh 0.5): ").strip())
        typing_delay = max(0.1, typing_input)
    except:
        typing_delay = 0.5
    
    # Lấy fb_dtsg và jazoest
    uid = get_uid(cookie)
    fb_dtsg, jazoest = get_fb_dtsg_jazoest(cookie, uid)
    if not fb_dtsg:
        print("Khong lay duoc fb_dtsg")
        return
    
    # Nhập nhiều cookie để chạy task
    print("\n" + "="*50)
    print("NHAP COOKIE CHO TASK (moi cookie la 1 task)")
    print("Nhap 'done' de ket thuc")
    print("="*50)
    
    cookie_list = []
    count = 1
    while True:
        cookie_input = input(f"Cookie {count}> ").strip()
        if cookie_input.lower() == 'done':
            break
        if cookie_input:
            cookie_list.append(cookie_input)
            count += 1
    
    if not cookie_list:
        print("Khong co cookie nao duoc nhap")
        return
    
    # Tạo task cho từng cookie
    print(f"\nDang tao {len(cookie_list)} task...")
    for cookie_item in cookie_list:
        task_counter += 1
        task = Task(task_counter, cookie_item, selected_thread['thread_id'], 
                   selected_members, message_content, delay, typing_delay, fb_dtsg, jazoest)
        task.start()
        tasks.append(task)
        user_id = get_token(cookie_item).split('|')[0] if '|' in cookie_item else cookie_item[:20]
        print(f"{COLOR_SUCCESS}Da tao Task {task_counter} cho UID: {user_id}{COLOR_RESET}")
    
    print(f"\n{COLOR_SUCCESS}Da tao xong {len(cookie_list)} task{COLOR_RESET}")

def show_help():
    print("\n" + "="*50)
    print("DANH SACH LENH")
    print("="*50)
    print(f"{COLOR_INFO}add{COLOR_RESET}     - Them task moi (tu dong quet nhom va thanh vien)")
    print(f"{COLOR_INFO}stop{COLOR_RESET}    - Dung task theo so thu tu")
    print(f"{COLOR_INFO}list{COLOR_RESET}    - Liet ke tat ca task dang chay")
    print(f"{COLOR_INFO}delay{COLOR_RESET}   - Thay doi thoi gian delay giua cac tin nhan")
    print(f"{COLOR_INFO}typing{COLOR_RESET}  - Bat/tat che do typing indicator")
    print(f"{COLOR_INFO}stopall{COLOR_RESET} - Dung tat ca task dang chay")
    print(f"{COLOR_INFO}help{COLOR_RESET}    - Hien thi danh sach lenh nay")
    print(f"{COLOR_INFO}exit{COLOR_RESET}    - Thoat chuong trinh")
    print("="*50)
    print(f"\n{COLOR_WARNING}Ghi chu:{COLOR_RESET}")
    print("- Tu dong quet nhom chat va thanh vien")
    print("- Tag nhieu nguoi cung luc")
    print("- Moi task su dung User-Agent rieng")
    print("="*50 + "\n")

def stop_task():
    global tasks
    if not tasks:
        print("Khong co task nao dang chay")
        return
    
    print("\nDanh sach task:")
    for i, task in enumerate(tasks):
        status = "DANG CHAY" if task.running else "DA DUNG"
        uptime = get_uptime(task.start_time)
        user_id = get_token(task.cookie).split('|')[0] if '|' in task.cookie else task.cookie[:20]
        print(f"{i+1}. Task {task.task_id} - UID: {user_id} - OK:{task.success} FAIL:{task.fail} - Uptime:{uptime} - {status}")
    
    try:
        choice = int(input("Chon task de dung (nhap so): ")) - 1
        if 0 <= choice < len(tasks):
            tasks[choice].stop()
            print(f"{COLOR_SUCCESS}Da dung Task {tasks[choice].task_id}{COLOR_RESET}")
            tasks.pop(choice)
    except:
        print("Lua chon khong hop le")

def list_tasks():
    if not tasks:
        print("Khong co task nao dang chay")
        return
    
    print("\n" + "="*70)
    print("DANH SACH TASK")
    print("="*70)
    for i, task in enumerate(tasks):
        status = f"{COLOR_SUCCESS}DANG CHAY{COLOR_RESET}" if task.running else f"{COLOR_ERROR}DA DUNG{COLOR_RESET}"
        uptime = get_uptime(task.start_time)
        user_id = get_token(task.cookie).split('|')[0] if '|' in task.cookie else task.cookie[:20]
        print(f"{i+1}. Task {task.task_id} | UID: {user_id} | Delay: {task.delay}s | Typing: {task.typing_delay}s | OK:{task.success} FAIL:{task.fail} | Uptime:{uptime} | {status}")
    print("="*70)

def stop_all():
    global tasks
    print("Dang dung tat ca task...")
    for task in tasks:
        task.stop()
    tasks.clear()
    print("Da dung tat ca")

def set_delay():
    global current_delay
    try:
        val = float(input("Nhap delay moi (giay): ").strip())
        current_delay = val
        print(f"{COLOR_SUCCESS}Da doi delay thanh {val} giay{COLOR_RESET}")
    except:
        print("Delay khong hop le")

def set_typing():
    global simulate_typing
    choice = input("Bat che do typing? (y/n): ").strip().lower()
    if choice in ['y', 'yes', '1']:
        simulate_typing = True
        print(f"{COLOR_SUCCESS}Da bat che do typing{COLOR_RESET}")
    else:
        simulate_typing = False
        print(f"{COLOR_SUCCESS}Da tat che do typing{COLOR_RESET}")

def auto_clean_memory():
    def clean_loop():
        while True:
            time.sleep(60)
            gc.collect()
            if psutil:
                process = psutil.Process()
                memory = process.memory_info().rss / 1024 / 1024
                print(f"\n{COLOR_INFO}[CLEAN] Ram usage: {memory:.2f} MB{COLOR_RESET}")
    thread = threading.Thread(target=clean_loop, daemon=True)
    thread.start()

def main():
    clear()
    global running, tasks
    
    auto_clean_memory()
    
    print("="*60)
    print("CHUONG TRINH GUI TIN NHAN FACEBOOK - AUTO SCAN & TAG")
    print("Tinh nang: Quet ID tu dong, tag nhieu nguoi, typing indicator")
    print("="*60)
    print("Go 'help' de xem danh sach lenh")
    print("="*60)
    
    # Thêm task đầu tiên
    add_multiple_tasks()
    
    print(f"\n{COLOR_INFO}Da khoi dong xong. Nhap lenh de dieu khien (go help de xem lenh){COLOR_RESET}")
    
    while running:
        try:
            cmd = input("\n[CMD] > ").strip().lower()
            
            if cmd == 'add':
                add_multiple_tasks()
            elif cmd == 'stop':
                stop_task()
            elif cmd == 'list':
                list_tasks()
            elif cmd == 'delay':
                set_delay()
            elif cmd == 'typing':
                set_typing()
            elif cmd == 'stopall':
                stop_all()
            elif cmd == 'help':
                show_help()
            elif cmd == 'exit':
                stop_all()
                running = False
                break
            elif cmd == '':
                continue
            else:
                print(f"{COLOR_WARNING}Lenh khong hop le. Go 'help' de xem danh sach lenh{COLOR_RESET}")
                
        except KeyboardInterrupt:
            stop_all()
            break
        except Exception as e:
            print(f"Loi: {e}")
    
    print("\nCam on da su dung tool!")

if __name__ == "__main__":
    main()
