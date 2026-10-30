

> Ghi chú (VN-only): các nền tảng Feishu / DingTalk / WeChat Work đã bị gỡ; adapter còn lại là Discord. Lệnh `/analyze` chỉ nhận mã Việt Nam.

## I. Thiết kế tổng thể

```mermaid
flowchart TB
    subgraph Platforms ["Nền tảng bên ngoài"]
        DC[Discord]
        More["Nền tảng khác..."]
    end

    subgraph BotModule ["Mô-đun bot/"]
        WH[Webhook Server]
        Adapters["Adapter nền tảng"]
        Dispatcher["Bộ phân phối lệnh"]
        Commands["Bộ xử lý lệnh"]
    end

    subgraph Core ["Mô-đun lõi hiện có"]
        AS[AnalysisService]
        MA[MarketAnalyzer]
        NS[NotificationService]
    end

    DC -->|Interactions / Bot| WH

    WH --> Adapters
    Adapters -->|"Định dạng tin nhắn thống nhất"| Dispatcher
    Dispatcher --> Commands
    Commands --> AS
    Commands --> MA
    Commands --> NS
```



## II. Cấu trúc thư mục

Tạo thư mục `bot/` mới ở thư mục gốc dự án:

```
bot/
├── __init__.py             # Entry point của mô-đun, export các lớp chính
├── models.py               # Mô hình tin nhắn/phản hồi thống nhất
├── dispatcher.py           # Bộ phân phối lệnh (lõi)
├── commands/               # Bộ xử lý lệnh
│   ├── __init__.py
│   ├── base.py             # Lớp cơ sở trừu tượng của lệnh
│   ├── analyze.py          # /analyze phân tích cổ phiếu/chỉ số
│   ├── market.py           # /market tổng kết thị trường
│   ├── help.py             # /help thông tin trợ giúp
│   └── status.py           # /status trạng thái hệ thống
└── platforms/              # Adapter nền tảng
    ├── __init__.py
    ├── base.py             # Lớp cơ sở trừu tượng của nền tảng
    └── discord.py          # Bot Discord
```

## III. Thiết kế trừu tượng cốt lõi

### 3.1 Mô hình tin nhắn thống nhất (`bot/models.py`)

```python
@dataclass
class BotMessage:
    """Mô hình tin nhắn bot thống nhất"""
    platform: str           # Định danh nền tảng: discord, v.v.
    user_id: str            # ID người gửi
    user_name: str          # Tên người gửi
    chat_id: str            # ID phiên (chat nhóm hoặc chat riêng)
    chat_type: str          # Loại phiên: group/private
    content: str            # Nội dung văn bản của tin nhắn
    raw_data: Dict          # Dữ liệu request gốc (đặc thù nền tảng)
    timestamp: datetime     # Thời gian tin nhắn
    mentioned: bool = False # Có @ bot hay không

@dataclass
class BotResponse:
    """Mô hình phản hồi bot thống nhất"""
    text: str               # Văn bản trả lời
    markdown: bool = False  # Có phải Markdown không
    at_user: bool = True    # Có @ người gửi không
```

### 3.2 Lớp cơ sở adapter nền tảng (`bot/platforms/base.py`)

```python
class BotPlatform(ABC):
    """Lớp cơ sở trừu tượng của adapter nền tảng"""
    
    @property
    @abstractmethod
    def platform_name(self) -> str:
        """Tên định danh nền tảng"""
        pass
    
    @abstractmethod
    def verify_request(self, headers: Dict, body: bytes) -> bool:
        """Xác minh chữ ký request (kiểm tra bảo mật)"""
        pass
    
    @abstractmethod
    def parse_message(self, data: Dict) -> Optional[BotMessage]:
        """Phân tích tin nhắn nền tảng thành định dạng thống nhất"""
        pass
    
    @abstractmethod
    def format_response(self, response: BotResponse) -> Dict:
        """Chuyển phản hồi thống nhất sang định dạng nền tảng"""
        pass
```

### 3.3 Lớp cơ sở lệnh (`bot/commands/base.py`)

```python
class BotCommand(ABC):
    """Lớp cơ sở trừu tượng của bộ xử lý lệnh"""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Tên lệnh (ví dụ 'analyze')"""
        pass
    
    @property
    @abstractmethod
    def aliases(self) -> List[str]:
        """Bí danh lệnh (ví dụ ['a', 'phantich'])"""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """Mô tả lệnh"""
        pass
    
    @property
    @abstractmethod
    def usage(self) -> str:
        """Hướng dẫn sử dụng"""
        pass
    
    @abstractmethod
    async def execute(self, message: BotMessage, args: List[str]) -> BotResponse:
        """Thực thi lệnh"""
        pass
```

### 3.4 Bộ phân phối lệnh (`bot/dispatcher.py`)

```python
class CommandDispatcher:
    """Bộ phân phối lệnh - mẫu singleton"""
    
    def __init__(self):
        self._commands: Dict[str, BotCommand] = {}
        self._aliases: Dict[str, str] = {}
    
    def register(self, command: BotCommand) -> None:
        """Đăng ký lệnh"""
        self._commands[command.name] = command
        for alias in command.aliases:
            self._aliases[alias] = command.name
    
    def dispatch(self, message: BotMessage) -> BotResponse:
        """Phân phối tin nhắn tới lệnh tương ứng"""
        # 1. Phân tích lệnh và tham số
        # 2. Tìm bộ xử lý lệnh
        # 3. Thực thi và trả về phản hồi
```

## IV. Các lệnh đã hỗ trợ

| Lệnh | Bí danh | Mô tả | Ví dụ |

|------|------|------|------|

| /analyze | /a, phantich, pt | Phân tích cổ phiếu chỉ định hoặc chỉ số đã đăng ký | `/analyze HPG`, `/analyze VNINDEX`, `/analyze FPT.VN` |

| /market | /m, thitruong, diemlai, tongquan | Tổng kết thị trường | `/market` |

| /batch | /b, hangloat, tatca | Phân tích hàng loạt danh sách theo dõi | `/batch` |

| /help | /h, trogiup, ? | Hiển thị thông tin trợ giúp | `/help` |

| /status | /s, trangthai, info | Trạng thái hệ thống | `/status` |

### Phạm vi hỗ trợ của `/analyze`

- Cổ phiếu Việt Nam: mã trần `HPG`, hậu tố `HPG.VN`, tiền tố `vnHPG`; chứng chỉ quỹ `FUEVN100`, `E1VFVN30`. Chỉ số: `VNINDEX`, `VN30`, `HNXIndex`... Định dạng chi tiết xem [Phạm vi thị trường](market-support.md).
- Mã ngoài thị trường Việt Nam (ví dụ `600519`, `hk00700`, `AAPL`) hoặc tên không nhận diện được: trả lỗi rõ ràng, không tạo task.

## V. `/status` và chẩn đoán cấu hình mô hình

### Các tầng cấu hình và căn cứ đánh giá khả dụng

- Khả dụng LLM mà `/status` hiển thị tuân theo thứ tự ưu tiên runtime thống nhất của hệ thống:
  - `LITELLM_CONFIG`（LiteLLM YAML）
  - `LLM_CHANNELS`
  - Key legacy provider (`GEMINI_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `DEEPSEEK_API_KEY`)
- Khi mô hình chính (`LITELLM_MODEL` hoặc `AGENT_LITELLM_MODEL`) không có nguồn khả dụng ở tầng đang kích hoạt, sẽ hiển thị "Chưa cấu hình dịch vụ AI, tính năng phân tích không khả dụng", và giữ lại dòng nguyên nhân mà người dùng nhìn thấy.
- Ràng buộc dependency runtime trong `requirements.txt` của repo này là `litellm>=1.80.10,!=1.82.7,!=1.82.8,<1.99.0`; trong ràng buộc này, luồng này căn cứ vào hành vi tương thích hiện có.
- Quy tắc chẩn đoán này nhất quán với kiểm tra LLM của `GET /api/v1/system/config/setup/status`: `LITELLM_CONFIG`/`LLM_CHANNELS` có ưu tiên cao; khi chuyển chế độ sẽ không âm thầm migrate, việc quay lại chế độ cũ do người dùng tự khôi phục tường minh giá trị cũ hoặc rollback.

### Ranh giới fallback và migrate

- Khi một trong hai `LITELLM_CONFIG` và `LLM_CHANNELS` có hiệu lực, cấu hình legacy ở tầng dưới sẽ bị tầng đó bỏ qua (không tiếp tục làm nguồn cho lần gọi này).
- Phần tăng cường chẩn đoán không thực hiện silent migration: không chủ động xoá trắng/xoá các giá trị cũ của `GEMINI_*`, `OPENAI_*`, `ANTHROPIC_*`, `LITELLM_*`, chỉ nhắc trong chẩn đoán khả dụng.

### Nguồn tương thích chính thức (dùng để đối chiếu khi xử lý sự cố)

- Trang chủ LiteLLM: <https://docs.litellm.ai/>
- Hướng dẫn LiteLLM OpenAI Compatible: <https://docs.litellm.ai/docs/providers/openai_compatible>
- OpenAI Chat API: <https://platform.openai.com/docs/api-reference/chat>
- Tài liệu DeepSeek API: <https://api-docs.deepseek.com/>
- Hướng dẫn tương thích Kimi Moonshot: <https://platform.moonshot.ai/docs/guide/compatibility>
- Hướng dẫn tương thích Gemini OpenAI: <https://ai.google.dev/gemini-api/docs/openai>
- Tài liệu Ollama API: <https://github.com/ollama/ollama/blob/main/docs/api.md>

## VI. Định tuyến Webhook

Đăng ký route trong [api/v1/router.py](../api/v1/router.py):

```python
# Route Webhook
# Discord: Interactions endpoint / Bot (xem docs/bot/discord-bot-config.md)
```

## Cấu hình

Thêm cấu hình bot trong [config.py](../src/config.py):

```python
# === Cấu hình bot ===
bot_enabled: bool = False              # Có bật bot không
bot_command_prefix: str = "/"          # Tiền tố lệnh

# Bot Discord
discord_bot_token: str                 # Đã có
discord_interactions_public_key: str   # Kiểm tra chữ ký Interactions
```

## Hướng dẫn mở rộng
### Cách thêm một nền tảng thông báo mới

1. Tạo file mới trong `bot/platforms/`
2. Kế thừa lớp cơ sở `BotPlatform`
3. Triển khai `verify_request`, `parse_message`, `format_response`
4. Đăng ký endpoint Webhook trong route

### Cách thêm lệnh mới

1. Tạo file mới trong `bot/commands/`
2. Kế thừa lớp cơ sở `BotCommand`
3. Triển khai phương thức `execute`
4. Đăng ký lệnh trong bộ phân phối

## Cấu hình liên quan đến bảo mật

- Hỗ trợ giới hạn tần suất lệnh (chống spam)
- Thao tác nhạy cảm (như phân tích hàng loạt) có thể đặt whitelist quyền

Thêm cấu hình bảo mật bot trong [config.py](../src/config.py):

```python
    bot_rate_limit_requests: int = 10     # Giới hạn tần suất: số request tối đa trong cửa sổ
    bot_rate_limit_window: int = 60       # Giới hạn tần suất: thời gian cửa sổ (giây)
    bot_admin_users: List[str] = field(default_factory=list)  # Danh sách ID người dùng quản trị, giới hạn thao tác nhạy cảm
```
