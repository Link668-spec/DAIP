import tornado.ioloop
import tornado.web
import tornado.websocket
import json
import emoji
from datetime import datetime
from config import SERVER_HOST, SERVER_PORT, MESSAGE_TYPE, SERVERS, SPECIAL_COMMANDS

# 全局用户存储
class User:
    def __init__(self, nickname, ws):
        self.nickname = nickname
        self.ws = ws
        self.join_time = datetime.now()

# 在线用户字典 {nickname: User对象}
online_users = {}

# WebSocket 处理器
class ChatWebSocketHandler(tornado.websocket.WebSocketHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = None
    
    def check_origin(self, origin):
        # 允许跨域请求
        return True
    
    def open(self):
        # 连接建立时的处理
        pass
    
    def on_message(self, message):
        try:
            data = json.loads(message)
            
            # 处理用户登录
            if data.get('type') == 'login':
                nickname = data.get('nickname')
                
                # 检查昵称是否已存在
                if nickname in online_users:
                    self.write_message(json.dumps({
                        'type': 'login_failed',
                        'message': '昵称已被使用，请更换昵称'
                    }))
                    return
                
                # 创建用户对象并保存
                self.user = User(nickname, self)
                online_users[nickname] = self.user
                
                # 发送登录成功消息给当前用户
                self.write_message(json.dumps({
                    'type': 'login_success',
                    'nickname': nickname,
                    'message': f'欢迎 {nickname} 加入聊天室！'
                }))
                
                # 广播用户加入消息
                self.broadcast_message({
                    'type': MESSAGE_TYPE['USER_JOIN'],
                    'nickname': nickname,
                    'message': f'{nickname} 加入了聊天室',
                    'timestamp': datetime.now().strftime('%H:%M:%S')
                }, exclude=self.user)
                
                # 更新所有用户的在线列表
                self.update_user_list()
                
            # 处理聊天消息
            elif data.get('type') == 'chat' and self.user:
                content = data.get('content', '')
                
                # 处理特殊指令
                if content.startswith(SPECIAL_COMMANDS['MOVIE']):
                    # 电影播放功能，使用解析接口并返回iframe
                    movie_url = content[len(SPECIAL_COMMANDS['MOVIE']):].strip()
                    if movie_url:
                        # 构建解析地址
                        parsed_url = f"https://jx.m3u8.tv/jiexi/?url={movie_url}"
                        # 创建iframe HTML
                        iframe_html = f'<iframe src="{parsed_url}" width="400" height="400" frameborder="0" allowfullscreen></iframe>'
                        
                        # 广播消息给所有用户，包含iframe
                        self.broadcast_message({
                            'type': MESSAGE_TYPE['TEXT'],
                            'sender': self.user.nickname,
                            'message': iframe_html,
                            'timestamp': datetime.now().strftime('%H:%M:%S')
                        })
                    else:
                        # 如果没有提供URL，提示用户
                        response = {
                            'type': MESSAGE_TYPE['SYSTEM'],
                            'message': '请提供电影链接，格式：@电影 链接地址',
                            'timestamp': datetime.now().strftime('%H:%M:%S')
                        }
                        self.write_message(json.dumps(response))
                    
                elif content.startswith(SPECIAL_COMMANDS['AI_CHAT']):
                    # AI对话功能（简化版，返回模拟回复）
                    ai_query = content[len(SPECIAL_COMMANDS['AI_CHAT']):].strip()
                    ai_response = self.get_ai_response(ai_query)
                    response = {
                        'type': MESSAGE_TYPE['SYSTEM'],
                        'sender': '川小农',
                        'message': ai_response,
                        'timestamp': datetime.now().strftime('%H:%M:%S')
                    }
                    self.write_message(json.dumps(response))
                    
                else:
                    # 处理emoji表情
                    content = emoji.emojize(content, variant='emoji_type')
                    
                    # 广播聊天消息
                    self.broadcast_message({
                        'type': MESSAGE_TYPE['TEXT'],
                        'sender': self.user.nickname,
                        'message': content,
                        'timestamp': datetime.now().strftime('%H:%M:%S')
                    })
                    
            # 处理用户退出
            elif data.get('type') == 'logout' and self.user:
                self.handle_user_leave()
                
        except Exception as e:
            print(f'处理消息时出错: {e}')
    
    def on_close(self):
        # 连接关闭时处理用户离开
        if self.user:
            self.handle_user_leave()
    
    def handle_user_leave(self):
        nickname = self.user.nickname
        if nickname in online_users:
            del online_users[nickname]
            
            # 广播用户离开消息
            self.broadcast_message({
                'type': MESSAGE_TYPE['USER_LEAVE'],
                'nickname': nickname,
                'message': f'{nickname} 离开了聊天室',
                'timestamp': datetime.now().strftime('%H:%M:%S')
            })
            
            # 更新所有用户的在线列表
            self.update_user_list()
    
    def broadcast_message(self, message, exclude=None):
        # 广播消息给所有在线用户，可选择排除某个用户
        for user in online_users.values():
            if exclude and user == exclude:
                continue
            try:
                user.ws.write_message(json.dumps(message))
            except:
                # 如果发送失败，可能是连接已断开
                pass
    
    def update_user_list(self):
        # 获取在线用户列表
        user_list = list(online_users.keys())
        
        # 发送给所有在线用户
        for user in online_users.values():
            try:
                user.ws.write_message(json.dumps({
                    'type': MESSAGE_TYPE['USER_LIST'],
                    'users': user_list
                }))
            except:
                pass
    
    def get_ai_response(self, query):
        # 模拟AI回复
        responses = [
            '你好！我是川小农，很高兴为你服务。',
            '这个问题很有趣，让我思考一下...',
            '谢谢你的提问，我会尽力帮助你。',
            '建议你尝试一下不同的角度来看待这个问题。',
            '我认为这是一个很好的想法！'
        ]
        return responses[hash(query) % len(responses)]

# 登录页面处理器
class LoginHandler(tornado.web.RequestHandler):
    def get(self):
        self.render('login.html', servers=SERVERS)

# 聊天页面处理器
class ChatHandler(tornado.web.RequestHandler):
    def get(self):
        nickname = self.get_argument('nickname', None)
        if not nickname:
            self.redirect('/')
        self.render('chat.html', nickname=nickname)

# 主应用
def make_app():
    return tornado.web.Application([
        (r'/', LoginHandler),
        (r'/chat', ChatHandler),
        (r'/ws', ChatWebSocketHandler),
        (r'/static/(.*)', tornado.web.StaticFileHandler, {'path': 'static'}),
    ], template_path='templates')

if __name__ == '__main__':
    app = make_app()
    app.listen(SERVER_PORT, SERVER_HOST)
    print(f'服务器启动在 http://{SERVER_HOST}:{SERVER_PORT}')
    tornado.ioloop.IOLoop.current().start()