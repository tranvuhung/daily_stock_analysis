# -*- coding: utf-8 -*-
"""
Pushover notification sender

Responsibilities:
1. Send Pushover messages via the Pushover API
"""
import logging
from typing import Optional
from datetime import datetime
import requests

from src.config import Config
from src.formatters import markdown_to_plain_text
from src.report_language import get_report_labels


logger = logging.getLogger(__name__)


class PushoverSender:
    
    def __init__(self, config: Config):
        """
        Initialise the Pushover configuration

        Args:
            config: configuration object
        """
        self._pushover_config = {
            'user_key': getattr(config, 'pushover_user_key', None),
            'api_token': getattr(config, 'pushover_api_token', None),
        }
        # Nhãn theo ngôn ngữ báo cáo cho tiêu đề/tên mặc định của kênh.
        # Report-language labels for default channel titles/names.
        self._sender_labels = get_report_labels(getattr(config, "report_language", None))
        
    def _is_pushover_configured(self) -> bool:
        """Check whether the Pushover configuration is complete"""
        return bool(self._pushover_config['user_key'] and self._pushover_config['api_token'])

    def send_to_pushover(
        self,
        content: str,
        title: Optional[str] = None,
        *,
        timeout_seconds: Optional[float] = None,
    ) -> bool:
        """
        Push a message to Pushover
        
        Pushover API format:
        POST https://api.pushover.net/1/messages.json
        {
            "token": "application API token",
            "user": "user key",
            "message": "message content",
            "title": "title (optional)"
        }
        
        Pushover features:
        - Push to iOS/Android/desktop platforms
        - Message limit of 1024 characters
        - Priority settings
        - HTML format support
        
        Args:
            content: message content (Markdown, converted to plain text)
            title: message title (optional, defaults to the stock analysis report title)

        Returns:
            Whether the send succeeded
        """
        if not self._is_pushover_configured():
            logger.warning("Pushover configuration incomplete, skipping push notification")
            return False
        
        user_key = self._pushover_config['user_key']
        api_token = self._pushover_config['api_token']
        
        # Pushover API endpoint
        api_url = "https://api.pushover.net/1/messages.json"
        
        # Resolve the message title
        if title is None:
            date_str = datetime.now().strftime('%Y-%m-%d')
            title = f"📈 {self._sender_labels['report_title']} - {date_str}"
        
        # Pushover message limit is 1024 characters
        max_length = 1024
        
        # Convert Markdown to plain text (Pushover supports HTML, but plain text is more portable)
        plain_content = markdown_to_plain_text(content)
        
        if len(plain_content) <= max_length:
            # Send as a single message
            return self._send_pushover_message(api_url, user_key, api_token, plain_content, title, timeout_seconds=timeout_seconds)
        else:
            # Send long messages in chunks
            return self._send_pushover_chunked(
                api_url,
                user_key,
                api_token,
                plain_content,
                title,
                max_length,
                timeout_seconds=timeout_seconds,
            )
      
    def _send_pushover_message(
        self, 
        api_url: str, 
        user_key: str, 
        api_token: str, 
        message: str, 
        title: str,
        priority: int = 0,
        *,
        timeout_seconds: Optional[float] = None,
    ) -> bool:
        """
        Send a single Pushover message
        
        Args:
            api_url: Pushover API endpoint
            user_key: user key
            api_token: application API token
            message: message content
            title: message title
            priority: priority (-2 to 2, default 0)
        """
        try:
            payload = {
                "token": api_token,
                "user": user_key,
                "message": message,
                "title": title,
                "priority": priority,
            }
            
            response = requests.post(api_url, data=payload, timeout=timeout_seconds or 30)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('status') == 1:
                    logger.info("Pushover message sent successfully")
                    return True
                else:
                    errors = result.get('errors', ['Lỗi không xác định'])
                    logger.error(f"Pushover returned an error: {errors}")
                    return False
            else:
                logger.error(f"Pushover request failed: HTTP {response.status_code}")
                logger.debug(f"Response body: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to send Pushover message: {e}")
            return False
    
    def _send_pushover_chunked(
        self, 
        api_url: str, 
        user_key: str, 
        api_token: str, 
        content: str, 
        title: str,
        max_length: int,
        *,
        timeout_seconds: Optional[float] = None,
    ) -> bool:
        """
        Send a long Pushover message in chunks
        
        Split by paragraph so each chunk stays within the maximum length
        """
        import time
        
        # Split by paragraph (separator line or double newline)
        if "────────" in content:
            sections = content.split("────────")
            separator = "────────"
        else:
            sections = content.split("\n\n")
            separator = "\n\n"
        
        chunks = []
        current_chunk = []
        current_length = 0
        
        for section in sections:
            # Compute the actual length after adding this section
            # join() only places separators between elements, not after each one
            # so the first element needs no separator, and each subsequent element needs one
            if current_chunk:
                # Elements already present: current length + separator + new section
                new_length = current_length + len(separator) + len(section)
            else:
                # First element, no separator needed
                new_length = len(section)
            
            if new_length > max_length:
                if current_chunk:
                    chunks.append(separator.join(current_chunk))
                current_chunk = [section]
                current_length = len(section)
            else:
                current_chunk.append(section)
                current_length = new_length
        
        if current_chunk:
            chunks.append(separator.join(current_chunk))
        
        total_chunks = len(chunks)
        success_count = 0
        
        logger.info(f"Pushover sending in batches: {total_chunks} batches total")
        
        for i, chunk in enumerate(chunks):
            # Add the page marker to the title
            chunk_title = f"{title} ({i+1}/{total_chunks})" if total_chunks > 1 else title
            
            if self._send_pushover_message(
                api_url,
                user_key,
                api_token,
                chunk,
                chunk_title,
                timeout_seconds=timeout_seconds,
            ):
                success_count += 1
                logger.info(f"Pushover batch {i+1}/{total_chunks} sent successfully")
            else:
                logger.error(f"Pushover batch {i+1}/{total_chunks} send failed")
            
            # Pause between batches to avoid hitting rate limits
            if i < total_chunks - 1:
                time.sleep(1)

        return success_count == total_chunks
