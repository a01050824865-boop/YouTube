import os
import logging
import threading
import urllib.request
from io import BytesIO
from PIL import Image
import yt_dlp
from ffmpeg_utils import get_ffmpeg_path

# Configure module-level logger
logger = logging.getLogger("YT_DCP")

class YTDLPLogger:
    """
    Redirects yt-dlp logs into standard python logging.
    """
    def debug(self, msg):
        # yt-dlp produces massive debug logs, only pipe actual info to avoid flooding
        if msg.startswith('[debug] '):
            logging.debug(msg)
        else:
            logger.info(msg)

    def info(self, msg):
        logger.info(msg)

    def warning(self, msg):
        logger.warning(msg)

    def error(self, msg):
        logger.error(msg)

class YoutubeDownloader:
    def __init__(self):
        self.ffmpeg_path = get_ffmpeg_path()
        self._current_progress = {}

    def fetch_video_info(self, url):
        """
        Fetches video metadata including title, channel, duration, and thumbnail.
        Returns a dictionary or raises an exception.
        """
        logger.info(f"Extracting metadata from URL: {url}")
        
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'skip_download': True,
            'logger': YTDLPLogger(),
            'nocheckcertificate': True,  # Bypass SSL certificate verification
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                info = ydl.extract_info(url, download=False)
                logger.info(f"Metadata extracted successfully: '{info.get('title')}'")
                
                # Fetch thumbnail
                thumbnail_url = info.get('thumbnail')
                thumbnail_image = None
                if thumbnail_url:
                    try:
                        logger.info("Downloading video thumbnail...")
                        import ssl
                        unverified_ctx = ssl._create_unverified_context()
                        # Request the image
                        req = urllib.request.Request(
                            thumbnail_url, 
                            headers={'User-Agent': 'Mozilla/5.0'}
                        )
                        with urllib.request.urlopen(req, timeout=5, context=unverified_ctx) as response:
                            img_data = response.read()
                            thumbnail_image = Image.open(BytesIO(img_data))
                        logger.info("Thumbnail downloaded successfully.")
                    except Exception as e:
                        logger.warning(f"Thumbnail download failed: {e}")
                
                # Formulate duration string
                duration_seconds = info.get('duration', 0)
                minutes, seconds = divmod(duration_seconds, 60)
                hours, minutes = divmod(minutes, 60)
                
                if hours > 0:
                    duration_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
                else:
                    duration_str = f"{minutes:02d}:{seconds:02d}"

                return {
                    'title': info.get('title', 'Unknown Title'),
                    'uploader': info.get('uploader', 'Unknown Channel'),
                    'duration': duration_str,
                    'thumbnail': thumbnail_image,
                    'formats': info.get('formats', []),
                    'original_info': info
                }
            except Exception as e:
                logger.error(f"Error fetching info: {str(e)}")
                raise Exception(f"Failed to fetch video information: {str(e)}")

    def start_download_thread(self, url, format_choice, output_path, progress_cb, finish_cb, error_cb):
        """
        Starts the download in a separate background thread.
        """
        thread = threading.Thread(
            target=self._download_worker,
            args=(url, format_choice, output_path, progress_cb, finish_cb, error_cb),
            daemon=True
        )
        thread.start()
        return thread

    def _download_worker(self, url, format_choice, output_path, progress_cb, finish_cb, error_cb):
        """
        Background worker that runs the actual yt-dlp download.
        """
        logger.info(f"Starting download thread. Output directory: '{output_path}'")
        logger.info(f"Selected quality format: '{format_choice}'")

        # Determine format code and postprocessors
        is_audio_only = format_choice == 'Audio Only (MP3)'
        
        ydl_opts = {
            'outtmpl': os.path.join(output_path, '%(title)s.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
            'logger': YTDLPLogger(),
            'nocheckcertificate': True,  # Bypass SSL certificate verification
        }

        # Add FFmpeg path if found
        if self.ffmpeg_path:
            ydl_opts['ffmpeg_location'] = self.ffmpeg_path
            logger.info(f"FFmpeg detected locally/globally. Binding path: {self.ffmpeg_path}")
        else:
            logger.warning("FFmpeg NOT detected! Multi-stream merging or high-quality downloads might fail.")

        # Setup format options based on selection
        if is_audio_only:
            ydl_opts['format'] = 'bestaudio/best'
            ydl_opts['postprocessors'] = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '320',
            }]
        else:
            # Map choice to yt-dlp format string
            choice_map = {
                'Best Quality': 'bestvideo+bestaudio/best',
                '2160p (4K)': 'bestvideo[height<=2160]+bestaudio/best',
                '1440p (2K)': 'bestvideo[height<=1440]+bestaudio/best',
                '1080p (Full HD)': 'bestvideo[height<=1080]+bestaudio/best',
                '720p (HD)': 'bestvideo[height<=720]+bestaudio/best',
                '480p': 'bestvideo[height<=480]+bestaudio/best',
            }
            ydl_opts['format'] = choice_map.get(format_choice, 'bestvideo+bestaudio/best')
            
            # Auto merge into mkv or mp4 using ffmpeg if both audio & video downloads are separate
            ydl_opts['merge_output_format'] = 'mp4'

        def custom_hook(d):
            if d['status'] == 'downloading':
                total_bytes = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                downloaded = d.get('downloaded_bytes', 0)
                
                percent = 0.0
                if total_bytes > 0:
                    percent = (downloaded / total_bytes) * 100
                
                speed = d.get('speed', 0) # bytes/sec
                eta = d.get('eta', 0)     # seconds
                
                # Format speed (e.g. 5.2 MB/s)
                if speed:
                    if speed > 1024 * 1024:
                        speed_str = f"{speed / (1024 * 1024):.2f} MB/s"
                    else:
                        speed_str = f"{speed / 1024:.2f} KB/s"
                else:
                    speed_str = "Calculating..."

                # Format ETA
                if eta:
                    eta_str = f"{int(eta)}s"
                else:
                    eta_str = "Unknown"

                # Send feedback
                progress_cb({
                    'status': 'downloading',
                    'percent': percent,
                    'speed': speed_str,
                    'eta': eta_str,
                    'downloaded': downloaded,
                    'total': total_bytes
                })
            elif d['status'] == 'finished':
                logger.info("Download completed. Transitioning to processing/merging stage.")
                progress_cb({
                    'status': 'merging',
                    'percent': 100.0,
                    'speed': '0.00 B/s',
                    'eta': '0s',
                })

        ydl_opts['progress_hooks'] = [custom_hook]

        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            logger.info("Download and post-processing completed successfully!")
            finish_cb()
        except Exception as e:
            logger.error(f"Download thread execution failed: {str(e)}")
            error_cb(str(e))

