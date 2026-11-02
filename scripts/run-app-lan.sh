#!/usr/bin/env bash
#
# run-app-lan.sh — chạy daily_stock_analysis để truy cập được qua địa chỉ IP của máy
# (từ điện thoại, máy khác cùng mạng LAN/Wi-Fi), thay vì chỉ 127.0.0.1.
#
# Đây là lớp bọc mỏng quanh scripts/run-app.sh, không nhân bản logic:
#   - đặt RUN_HOST=0.0.0.0 (lắng nghe mọi giao diện mạng) rồi chuyển lệnh sang run-app.sh;
#   - không sửa .env (WEBUI_HOST trong .env giữ nguyên, chỉ override qua --host);
#   - dò IP LAN của máy để in ra URL truy cập, kiểm tra health qua chính IP đó;
#   - cảnh báo khi ADMIN_AUTH_ENABLED chưa bật hoặc tường lửa macOS có thể chặn.
#
# Thin wrapper around run-app.sh that binds to 0.0.0.0 and prints LAN URLs.
#
# Dùng: ./scripts/run-app-lan.sh [start|serve|status|stop|smoke|ip] [tuỳ chọn của run-app.sh]
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
RUN_APP="$SCRIPT_DIR/run-app.sh"
cd "$REPO_ROOT"

info() { printf '==> %s\n' "$*"; }
warn() { printf '[!] %s\n' "$*" >&2; }
die()  { printf '[x] %s\n' "$*" >&2; exit 1; }

[[ -x "$RUN_APP" ]] || die "Không tìm thấy hoặc không chạy được $RUN_APP"

# Địa chỉ bind: mặc định mọi giao diện IPv4. Có thể đặt RUN_HOST=<IP cụ thể> để chỉ
# mở trên một card mạng.
export RUN_HOST="${RUN_HOST:-0.0.0.0}"

# --- Đọc giá trị .env (chỉ đọc, giống env_value của run-app.sh) ---------------
env_value() {
  local key="$1" default="${2:-}" line val
  [[ -f .env ]] || { printf '%s' "$default"; return 0; }
  line="$(grep -E "^[[:space:]]*${key}=" .env 2>/dev/null | tail -1 || true)"
  [[ -z "$line" ]] && { printf '%s' "$default"; return 0; }
  val="${line#*=}"
  val="$(printf '%s' "$val" | sed -e 's/[[:space:]]*$//' -e 's/^[[:space:]]*//' \
                                  -e 's/^"\(.*\)"$/\1/' -e "s/^'\(.*\)'\$/\1/")"
  [[ -z "$val" ]] && val="$default"
  printf '%s' "$val"
}

# --- Dò IP LAN ----------------------------------------------------------------
# Ưu tiên RUN_LAN_IP nếu người dùng tự đặt; sau đó lấy IP của giao diện đi ra
# default route; cuối cùng thử các card phổ biến.
detect_lan_ip() {
  if [[ -n "${RUN_LAN_IP:-}" ]]; then
    printf '%s' "$RUN_LAN_IP"; return 0
  fi
  # Bind vào một IP cụ thể thì đó chính là địa chỉ truy cập.
  if [[ "$RUN_HOST" != "0.0.0.0" && "$RUN_HOST" != "::" ]]; then
    printf '%s' "$RUN_HOST"; return 0
  fi

  local ip="" iface
  case "$(uname -s)" in
    Darwin)
      iface="$(route -n get default 2>/dev/null | awk '/interface:/ {print $2; exit}')"
      [[ -n "$iface" ]] && ip="$(ipconfig getifaddr "$iface" 2>/dev/null || true)"
      if [[ -z "$ip" ]]; then
        for iface in en0 en1 en2 en3; do
          ip="$(ipconfig getifaddr "$iface" 2>/dev/null || true)"
          [[ -n "$ip" ]] && break
        done
      fi
      ;;
    Linux)
      ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<NF;i++) if ($i=="src") {print $(i+1); exit}}')"
      [[ -z "$ip" ]] && ip="$(hostname -I 2>/dev/null | awk '{print $1}')"
      ;;
  esac
  printf '%s' "$ip"
}

# Liệt kê mọi IPv4 không phải loopback — máy có nhiều card (Wi-Fi + Ethernet + VPN)
# thì thiết bị khác có thể chỉ thấy một trong số đó.
all_ipv4() {
  if command -v ifconfig >/dev/null 2>&1; then
    ifconfig 2>/dev/null | awk '/inet / && $2 != "127.0.0.1" {print $2}'
  elif command -v ip >/dev/null 2>&1; then
    ip -4 -o addr show 2>/dev/null | awk '$4 !~ /^127\./ {split($4,a,"/"); print a[1]}'
  fi
}

# Cổng thực tế mà lệnh sẽ dùng: start lấy WEBUI_PORT của .env, các chế độ kiểm chứng
# dùng 8765 — khớp với cách run-app.sh chọn cổng.
effective_port() {
  local cmd="$1"
  if [[ -n "${RUN_PORT:-}" ]]; then
    printf '%s' "$RUN_PORT"
  elif [[ "$cmd" == "start" ]]; then
    env_value WEBUI_PORT 8000
  else
    printf '8765'
  fi
}

# --- Tiền kiểm bảo mật / mạng -------------------------------------------------
preflight_auth() {
  local cmd="$1" auth
  # Môi trường kiểm chứng (serve) dùng bản sao .env nên ADMIN_AUTH_ENABLED cũng theo .env.
  auth="$(env_value ADMIN_AUTH_ENABLED false | tr '[:upper:]' '[:lower:]')"
  if [[ "$auth" != "true" ]]; then
    warn "ADMIN_AUTH_ENABLED=$auth — BẤT KỲ AI cùng mạng cũng vào được Web UI/API ($cmd),"
    warn "kể cả trang Cài đặt (đọc/sửa API key). Nên bật ADMIN_AUTH_ENABLED=true trong .env"
    warn "trước khi mở ra mạng, và chỉ dùng trên mạng tin cậy (không dùng Wi-Fi công cộng)."
  else
    info "ADMIN_AUTH_ENABLED=true — truy cập từ máy khác cần đăng nhập."
  fi
}

preflight_firewall() {
  [[ "$(uname -s)" == "Darwin" ]] || return 0
  local fw=/usr/libexec/ApplicationFirewall/socketfilterfw state
  [[ -x "$fw" ]] || return 0
  state="$("$fw" --getglobalstate 2>/dev/null || true)"
  if [[ "$state" == *enabled* || "$state" == *"State = 1"* || "$state" == *"State = 2"* ]]; then
    warn "Tường lửa macOS đang bật — lần đầu macOS có thể hỏi cho phép Python nhận kết nối đến."
    warn "Chọn 'Allow'; nếu lỡ từ chối: System Settings > Network > Firewall > Options."
  fi
  if [[ "$state" == *"State = 2"* || "$state" == *"block all"* ]]; then
    warn "Tường lửa đang ở chế độ chặn MỌI kết nối đến — thiết bị khác sẽ không vào được."
  fi
}

print_lan_urls() {
  local port="$1" lan_ip="$2" ip
  echo
  if [[ -n "$lan_ip" ]]; then
    printf '    Truy cập từ máy khác : http://%s:%s/\n' "$lan_ip" "$port"
    printf '    API doc              : http://%s:%s/docs\n' "$lan_ip" "$port"
  else
    warn "Không dò được IP LAN — đặt RUN_LAN_IP=<ip> hoặc xem 'ifconfig'."
  fi
  printf '    Trên chính máy này   : http://127.0.0.1:%s/\n' "$port"
  local others
  others="$(all_ipv4 | grep -vxF "${lan_ip:-__none__}" || true)"
  if [[ -n "$others" && ( "$RUN_HOST" == "0.0.0.0" || "$RUN_HOST" == "::" ) ]]; then
    printf '    IP khác của máy      :'
    while IFS= read -r ip; do printf ' http://%s:%s/' "$ip" "$port"; done <<< "$others"
    echo
  fi
  echo
}

# Sau khi dịch vụ chạy nền: kiểm tra health qua chính IP LAN. Gọi từ máy mình tới IP
# của mình không đi qua tường lửa đầu vào, nên OK ở đây chưa bảo đảm máy khác vào được.
verify_lan() {
  local port="$1" lan_ip="$2" code
  [[ -n "$lan_ip" ]] || return 0
  code="$(curl -s -o /dev/null -m 5 -w '%{http_code}' "http://${lan_ip}:${port}/api/v1/health" 2>/dev/null || true)"
  if [[ "$code" == "200" ]]; then
    info "Health qua IP LAN http://${lan_ip}:${port} -> 200"
  else
    warn "Health qua IP LAN http://${lan_ip}:${port} -> $code — dịch vụ có thể chưa bind ra ngoài."
  fi
}

usage() {
  cat <<EOF
Dùng: $0 <lệnh> [tuỳ chọn]

Chạy ứng dụng lắng nghe trên RUN_HOST=0.0.0.0 để truy cập qua IP của máy
(điện thoại / máy khác cùng mạng). Mọi lệnh và tuỳ chọn được chuyển cho run-app.sh.

  start [--background] [--run-now] [--no-notify]
                         Dịch vụ thật (.env + DB thật + scheduler), mở ra mạng LAN.
                         Cổng lấy từ WEBUI_PORT trong .env (mặc định 8000).
  serve [--background]   Môi trường kiểm chứng cô lập (cổng 8765), mở ra mạng LAN.
  status | stop | smoke  Như run-app.sh.
  ip                     Chỉ in IP LAN và URL truy cập, không khởi động gì.

Biến môi trường:
  RUN_HOST=$RUN_HOST     địa chỉ bind (đặt một IP cụ thể để chỉ mở trên card đó)
  RUN_LAN_IP=<ip>        ép IP hiển thị khi dò tự động sai (vd. máy nhiều card mạng)
  RUN_PORT=<cổng>        đổi cổng (áp dụng cho cả start và serve)
  Các biến RUN_* khác: xem $RUN_APP help

Ví dụ:
  $0 start --background
  RUN_PORT=9000 $0 serve
  $0 ip
EOF
}

# --- Điều phối ----------------------------------------------------------------
cmd="${1:-start}"
case "$cmd" in
  -h|--help|help) usage; exit 0 ;;
esac

lan_ip="$(detect_lan_ip)"
port="$(effective_port "$cmd")"

case "$cmd" in
  ip)
    print_lan_urls "$port" "$lan_ip"
    ;;

  start|serve)
    shift || true
    background=0
    for arg in "$@"; do [[ "$arg" == "--background" ]] && background=1; done

    info "Chế độ LAN: bind $RUN_HOST:$port (không sửa WEBUI_HOST trong .env)"
    preflight_auth "$cmd"
    preflight_firewall

    if (( background )); then
      "$RUN_APP" "$cmd" "$@"
      verify_lan "$port" "$lan_ip"
      print_lan_urls "$port" "$lan_ip"
    else
      # Foreground: run-app.sh giữ terminal tới khi Ctrl+C, nên in URL LAN trước.
      print_lan_urls "$port" "$lan_ip"
      exec "$RUN_APP" "$cmd" "$@"
    fi
    ;;

  status|stop|smoke|dry-run|analyze|build-web)
    exec "$RUN_APP" "$@"
    ;;

  *)
    usage >&2; exit 2 ;;
esac
