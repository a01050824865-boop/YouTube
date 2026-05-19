import os
import logging
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from PIL import Image, ImageTk

from downloader import YoutubeDownloader
from ffmpeg_utils import is_ffmpeg_installed, get_ffmpeg_path, download_and_extract_ffmpeg

# Configure basic logging formatting
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
logger = logging.getLogger("YT_DCP")

# Set general appearance
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")  # Using default blue theme as a fallback base

class TkinterLogHandler(logging.Handler):
    """
    Thread-safe logging handler to dispatch logs to a CustomTkinter Textbox widget.
    """
    def __init__(self, textbox):
        super().__init__()
        self.textbox = textbox

    def emit(self, record):
        msg = self.format(record)
        def append_log():
            try:
                self.textbox.configure(state="normal")
                self.textbox.insert(tk.END, msg + "\n")
                self.textbox.see(tk.END)
                self.textbox.configure(state="disabled")
            except Exception:
                pass
        self.textbox.after(0, append_log)

class YouTubeDCPApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.downloader = YoutubeDownloader()
        self.download_folder = os.path.join(os.path.expanduser("~"), "Downloads")
        self.fetched_video_data = None
        self.thumbnail_tk = None

        # Configure window
        self.title("YT-DCP // 유튜브 동영상 다운로더 & 변환기")
        self.geometry("820x760")
        self.resizable(False, False)

        # Style colors (Dark Neon Theme)
        self.color_bg = "#0B0C10"          # Ultra dark space background
        self.color_card = "#1F2833"        # Card background
        self.color_primary = "#66FCF1"     # Cyber Cyan
        self.color_primary_hover = "#45A29E"
        self.color_accent = "#8B5CF6"      # Cyber Violet
        self.color_text = "#C5C6C7"
        self.color_alert = "#FF4C60"       # Danger Red
        self.color_success = "#2ECC71"     # Lime Green

        self.configure(fg_color=self.color_bg)

        # Build UI Elements
        self._create_widgets()
        self._check_ffmpeg_status()

    def _create_widgets(self):
        # Header/Title Layout
        title_frame = ctk.CTkFrame(self, fg_color="transparent")
        title_frame.pack(fill="x", padx=30, pady=(20, 10))

        title_label = ctk.CTkLabel(
            title_frame, 
            text="YT-DCP", 
            font=ctk.CTkFont(family="Consolas", size=32, weight="bold"),
            text_color=self.color_primary
        )
        title_label.pack(side="left")

        subtitle_label = ctk.CTkLabel(
            title_frame, 
            text=" // 핵심 다운로드 시스템", 
            font=ctk.CTkFont(family="Malgun Gothic", size=14, weight="normal"),
            text_color=self.color_text
        )
        subtitle_label.pack(side="left", pady=(12, 0))

        # FFmpeg Status Banner
        self.ffmpeg_banner = ctk.CTkFrame(self, fg_color="#2C1B18", border_width=1, border_color=self.color_alert, height=35)
        self.ffmpeg_banner.pack(fill="x", padx=30, pady=(0, 10))
        self.ffmpeg_banner.pack_propagate(False)

        self.ffmpeg_label = ctk.CTkLabel(
            self.ffmpeg_banner,
            text="⚠️ FFmpeg가 감지되지 않았습니다! 고화질(1080p+) 영상 병합 및 MP3 오디오 추출이 제한됩니다.",
            font=ctk.CTkFont(family="Malgun Gothic", size=11, weight="bold"),
            text_color=self.color_alert
        )
        self.ffmpeg_label.pack(side="left", padx=15, pady=5)

        self.ffmpeg_help_btn = ctk.CTkButton(
            self.ffmpeg_banner,
            text="설치 방법 안내",
            font=ctk.CTkFont(family="Malgun Gothic", size=11, weight="bold"),
            fg_color=self.color_alert,
            hover_color="#E74C3C",
            text_color="#FFFFFF",
            width=110,
            height=20,
            command=self._show_ffmpeg_guide
        )
        self.ffmpeg_help_btn.pack(side="right", padx=10, pady=5)

        self.ffmpeg_auto_btn = ctk.CTkButton(
            self.ffmpeg_banner,
            text="원클릭 자동 설치",
            font=ctk.CTkFont(family="Malgun Gothic", size=11, weight="bold"),
            fg_color=self.color_success,
            hover_color="#27AE60",
            text_color="#FFFFFF",
            width=110,
            height=20,
            command=self._async_auto_install_ffmpeg
        )
        self.ffmpeg_auto_btn.pack(side="right", padx=(0, 10), pady=5)

        # URL Input Area Card
        input_card = ctk.CTkFrame(self, fg_color=self.color_card, corner_radius=12)
        input_card.pack(fill="x", padx=30, pady=10)

        url_label = ctk.CTkLabel(
            input_card, 
            text="유튜브 동영상 링크 (URL 주소)", 
            font=ctk.CTkFont(family="Malgun Gothic", size=13, weight="bold"),
            text_color=self.color_text
        )
        url_label.pack(anchor="w", padx=20, pady=(15, 5))

        url_input_frame = ctk.CTkFrame(input_card, fg_color="transparent")
        url_input_frame.pack(fill="x", padx=20, pady=(0, 15))

        self.url_entry = ctk.CTkEntry(
            url_input_frame,
            placeholder_text="여기에 유튜브 동영상 링크 주소를 붙여넣어 주세요 (예: https://www.youtube.com/watch?...)",
            font=ctk.CTkFont(family="Malgun Gothic", size=12),
            fg_color="#0B0C10",
            border_color="#45A29E",
            text_color="#FFFFFF",
            height=40
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.fetch_btn = ctk.CTkButton(
            url_input_frame,
            text="분석하기",
            font=ctk.CTkFont(family="Malgun Gothic", size=13, weight="bold"),
            fg_color=self.color_primary,
            hover_color=self.color_primary_hover,
            text_color="#0B0C10",
            width=100,
            height=40,
            command=self._async_fetch_info
        )
        self.fetch_btn.pack(side="right")

        # Video Information & Download Options Card (Hidden initially, shown after fetching info)
        self.info_card = ctk.CTkFrame(self, fg_color=self.color_card, corner_radius=12)
        self.info_card.pack(fill="both", expand=True, padx=30, pady=10)
        
        # Placeholder inside info_card when no video is fetched yet
        self.placeholder_label = ctk.CTkLabel(
            self.info_card,
            text="상단에 유튜브 주소를 입력하고 '분석하기' 버튼을 눌러주세요.",
            font=ctk.CTkFont(family="Malgun Gothic", size=14, slant="italic"),
            text_color="#5D6D7E"
        )
        self.placeholder_label.pack(expand=True)

        # Actual info layout (starts hidden/unpacked)
        self.details_frame = ctk.CTkFrame(self.info_card, fg_color="transparent")
        
        # Left side: Thumbnail preview
        self.thumbnail_frame = ctk.CTkFrame(self.details_frame, width=200, height=120, fg_color="#0B0C10", corner_radius=8)
        self.thumbnail_frame.grid(row=0, column=0, rowspan=4, padx=15, pady=15, sticky="nsew")
        self.thumbnail_frame.grid_propagate(False)
        
        self.thumbnail_label = ctk.CTkLabel(self.thumbnail_frame, text="미리보기 없음", font=ctk.CTkFont(family="Malgun Gothic"), text_color="#5D6D7E")
        self.thumbnail_label.pack(expand=True)

        # Right side: Metadata details
        self.title_val_label = ctk.CTkLabel(
            self.details_frame, 
            text="동영상 제목이 여기에 표시됩니다.", 
            font=ctk.CTkFont(family="Malgun Gothic", size=14, weight="bold"),
            text_color="#FFFFFF",
            wraplength=450,
            justify="left"
        )
        self.title_val_label.grid(row=0, column=1, columnspan=2, padx=(10, 15), pady=(15, 5), sticky="w")

        self.uploader_label = ctk.CTkLabel(
            self.details_frame, 
            text="업로더: -", 
            font=ctk.CTkFont(family="Malgun Gothic", size=12),
            text_color=self.color_text
        )
        self.uploader_label.grid(row=1, column=1, padx=(10, 15), pady=2, sticky="w")

        self.duration_label = ctk.CTkLabel(
            self.details_frame, 
            text="재생 시간: -", 
            font=ctk.CTkFont(family="Malgun Gothic", size=12),
            text_color=self.color_text
        )
        self.duration_label.grid(row=1, column=2, padx=15, pady=2, sticky="w")

        # Choice layout inside details_frame
        options_label = ctk.CTkLabel(
            self.details_frame,
            text="다운로드 화질 / 포맷 선택:",
            font=ctk.CTkFont(family="Malgun Gothic", size=12, weight="bold"),
            text_color=self.color_text
        )
        options_label.grid(row=2, column=1, padx=(10, 5), pady=(10, 5), sticky="w")

        # Localized options
        self.format_combo = ctk.CTkComboBox(
            self.details_frame,
            values=[
                "최고 화질 (자동 병합)", 
                "2160p (4K 초고화질)", 
                "1440p (2K 고화질)", 
                "1080p (Full HD 화질)", 
                "720p (HD 화질)", 
                "480p 일반 화질", 
                "오디오만 추출 (MP3 고음질)"
            ],
            width=220,
            font=ctk.CTkFont(family="Malgun Gothic", size=12),
            fg_color="#0B0C10",
            border_color="#45A29E"
        )
        self.format_combo.grid(row=2, column=2, padx=10, pady=(10, 5), sticky="w")

        # Save Location Choice
        self.folder_btn = ctk.CTkButton(
            self.details_frame,
            text="저장 폴더 선택",
            font=ctk.CTkFont(family="Malgun Gothic", size=12, weight="bold"),
            fg_color=self.color_accent,
            hover_color="#7C3AED",
            text_color="#FFFFFF",
            width=130,
            command=self._select_folder
        )
        self.folder_btn.grid(row=3, column=1, padx=(10, 5), pady=10, sticky="w")

        self.folder_label = ctk.CTkLabel(
            self.details_frame,
            text="저장 위치: " + self._truncate_path(self.download_folder),
            font=ctk.CTkFont(family="Malgun Gothic", size=11),
            text_color=self.color_text
        )
        self.folder_label.grid(row=3, column=2, columnspan=2, padx=10, pady=10, sticky="w")

        # Download and Status Controls
        self.progress_frame = ctk.CTkFrame(self.info_card, fg_color="transparent")
        
        self.progress_bar = ctk.CTkProgressBar(self.progress_frame, progress_color=self.color_primary, height=12)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=20, pady=5)

        stats_frame = ctk.CTkFrame(self.progress_frame, fg_color="transparent")
        stats_frame.pack(fill="x", padx=20, pady=(2, 10))

        self.percent_label = ctk.CTkLabel(stats_frame, text="0%", font=ctk.CTkFont(size=11, weight="bold"), text_color=self.color_primary)
        self.percent_label.pack(side="left")

        self.speed_label = ctk.CTkLabel(stats_frame, text="다운로드 속도: --", font=ctk.CTkFont(family="Malgun Gothic", size=11), text_color=self.color_text)
        self.speed_label.pack(side="left", padx=30)

        self.eta_label = ctk.CTkLabel(stats_frame, text="남은 시간: --", font=ctk.CTkFont(family="Malgun Gothic", size=11), text_color=self.color_text)
        self.eta_label.pack(side="right")

        self.download_btn = ctk.CTkButton(
            self.info_card,
            text="다운로드 시작",
            font=ctk.CTkFont(family="Malgun Gothic", size=14, weight="bold"),
            fg_color=self.color_primary,
            hover_color=self.color_primary_hover,
            text_color="#0B0C10",
            height=45,
            command=self._start_download
        )

        # Log Window Area Card (Always visible at the bottom)
        log_card = ctk.CTkFrame(self, fg_color=self.color_card, corner_radius=12)
        log_card.pack(fill="both", expand=True, padx=30, pady=(10, 20))

        log_header = ctk.CTkLabel(
            log_card,
            text="시스템 상태 진단 및 다운로드 로그 콘솔",
            font=ctk.CTkFont(family="Malgun Gothic", size=12, weight="bold"),
            text_color=self.color_primary
        )
        log_header.pack(anchor="w", padx=15, pady=(10, 5))

        self.log_textbox = ctk.CTkTextbox(
            log_card,
            font=ctk.CTkFont(family="Consolas", size=11),
            fg_color="#0B0C10",
            text_color="#A9DFBF",  # Light cyber-green terminal logs
            border_color="#45A29E",
            border_width=1,
            state="disabled"
        )
        self.log_textbox.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        # Hook standard logging to the GUI Textbox
        self.log_handler = TkinterLogHandler(self.log_textbox)
        logging.getLogger().addHandler(self.log_handler)

        logger.info("유튜브 다운로더 엔진이 활성화되었습니다. 주소를 입력받을 준비가 되었습니다.")

    def _check_ffmpeg_status(self):
        """
        Verify FFmpeg installation on launch and toggle warnings.
        """
        if is_ffmpeg_installed():
            self.ffmpeg_banner.pack_forget()
            logger.info("FFmpeg 자가진단: FFmpeg 검사 정상. 모든 다운로드/변환 기능이 활성화되었습니다.")
        else:
            self.ffmpeg_banner.pack(fill="x", padx=30, pady=(0, 10))
            logger.warning("FFmpeg 자가진단: FFmpeg가 설치되지 않았습니다. 1080p 고화질 영상 다운로드 및 MP3 오디오 변환 기능이 제한됩니다.")

    def _async_auto_install_ffmpeg(self):
        """
        Downloads and sets up FFmpeg inside the 'bin' folder dynamically in a background thread.
        """
        # Disable buttons to prevent duplicate triggers
        self.ffmpeg_auto_btn.configure(state="disabled", text="설치 중...")
        self.ffmpeg_help_btn.configure(state="disabled")
        
        # Display the progress frame
        self.placeholder_label.pack_forget()
        self.details_frame.pack_forget()
        self.download_btn.pack_forget()
        
        self.progress_frame.pack(fill="x", padx=20, pady=25)
        self.progress_bar.set(0)
        self.percent_label.configure(text="0%", text_color=self.color_primary)
        self.speed_label.configure(text="FFmpeg 자동 다운로드 시작 중...")
        self.eta_label.configure(text="")
        
        # Logger trigger
        logger.info("원클릭 FFmpeg 자동 설치 마법사를 호출했습니다. 안정 릴리즈 패키지 조회를 시작합니다...")

        def progress_callback(percent, status_text):
            def update_ui():
                self.progress_bar.set(percent / 100.0)
                self.percent_label.configure(text=f"{percent:.1f}%")
                self.speed_label.configure(text=status_text)
                
                # Print log every 5 percent to avoid massive terminal flood
                if int(percent) % 5 == 0 or percent == 100.0:
                    logger.info(f"[FFmpeg 설치 진행] {status_text}")
            self.after(0, update_ui)

        def worker():
            try:
                success = download_and_extract_ffmpeg(progress_callback)
                if success:
                    def on_success():
                        # Hide FFmpeg alert banner
                        self.ffmpeg_banner.pack_forget()
                        # Update path pointer in the downloader backend
                        self.downloader.ffmpeg_path = get_ffmpeg_path()
                        
                        messagebox.showinfo(
                            "설치 성공", 
                            "FFmpeg 엔진이 성공적으로 자동 설치되었습니다!\n"
                            "이제 최고화질(4K) 비디오 및 MP3 오디오 추출 기능을 즉시 사용하실 수 있습니다."
                        )
                        
                        # Reset main interface state
                        self.progress_frame.pack_forget()
                        self.placeholder_label.pack(expand=True)
                        logger.info("FFmpeg 자가진단: 엔진 자동 갱신 완료. 모든 시스템 기능이 잠금 해제되었습니다.")
                    self.after(0, on_success)
            except Exception as e:
                def on_error():
                    err_msg = str(e)
                    logger.error(f"FFmpeg 자동 설치 실패 오류: {err_msg}")
                    messagebox.showerror(
                        "설치 실패", 
                        f"FFmpeg 자동 다운로드 및 압축 해제 중 오류가 발생했습니다:\n{err_msg}\n\n"
                        "네트워크 상태를 확인하시거나 '설치 방법 안내' 버튼을 눌러 수동으로 설치해 주세요."
                    )
                    # Restore buttons
                    self.ffmpeg_auto_btn.configure(state="normal", text="원클릭 자동 설치")
                    self.ffmpeg_help_btn.configure(state="normal")
                    self.progress_frame.pack_forget()
                    self.placeholder_label.pack(expand=True)
                self.after(0, on_error)

        threading.Thread(target=worker, daemon=True).start()

    def _show_ffmpeg_guide(self):
        """
        Opens a helpful alert with simple installation instructions for Windows.
        """
        guide_text = (
            "💡 Windows용 FFmpeg 설치 방법 안내:\n\n"
            "방법 1: 프로젝트 폴더에 직접 수동 설치 (가장 추천!)\n"
            "1. 아래 공식 빌드 배포 링크에서 7z 압축 파일을 다운로드합니다:\n"
            "   https://www.gyan.dev/ffmpeg/builds/ffmpeg-git-essentials.7z\n"
            "2. 다운로드받은 파일의 압축을 해제합니다.\n"
            "3. 유튜브 다운로더 프로그램이 있는 본 폴더(d:\\YOUTube\\) 안에 'bin'이라는 이름의 새 폴더를 생성합니다.\n"
            "4. 압축을 푼 폴더 내부의 'bin' 폴더에서 'ffmpeg.exe'와 'ffprobe.exe'를 복사하여, 방금 새로 만든 'd:\\YOUTube\\bin\\' 폴더 안에 붙여넣습니다.\n"
            "5. 본 프로그램을 재실행하면 모든 경고가 사라집니다!\n\n"
            "방법 2: 명령 프롬프트/PowerShell로 자동 설치\n"
            "윈도우 시작 메뉴에서 'PowerShell'을 마우스 우클릭하여 '관리자 권한으로 실행'한 후, 아래 명령어를 실행하세요:\n"
            "   winget install Gyan.FFmpeg"
        )
        messagebox.showinfo("FFmpeg 설치 안내 가이드", guide_text)

    def _select_folder(self):
        chosen = filedialog.askdirectory(initialdir=self.download_folder)
        if chosen:
            self.download_folder = chosen
            self.folder_label.configure(text="저장 위치: " + self._truncate_path(chosen))
            logger.info(f"다운로드 경로 변경됨: '{chosen}'")

    def _truncate_path(self, path, limit=45):
        if len(path) <= limit:
            return path
        return "..." + path[-(limit - 3):]

    def _async_fetch_info(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("오류", "먼저 유튜브 링크 주소를 붙여넣어 주세요!")
            return

        self.fetch_btn.configure(state="disabled", text="분석 중...")
        self.placeholder_label.pack_forget()
        
        # Reset any previous info layout
        self.details_frame.pack_forget()
        self.progress_frame.pack_forget()
        self.download_btn.pack_forget()

        # Temporary status message in card
        self.loading_label = ctk.CTkLabel(
            self.info_card, 
            text="동영상 정보를 분석하는 중입니다. 잠시만 기다려 주세요...",
            font=ctk.CTkFont(family="Malgun Gothic", size=13, weight="bold"),
            text_color=self.color_primary
        )
        self.loading_label.pack(expand=True)

        # Threaded extraction
        def worker():
            try:
                data = self.downloader.fetch_video_info(url)
                self.after(0, lambda: self._on_fetch_success(data))
            except Exception as e:
                self.after(0, lambda: self._on_fetch_error(str(e)))

        threading.Thread(target=worker, daemon=True).start()

    def _on_fetch_success(self, data):
        self.loading_label.pack_forget()
        self.fetch_btn.configure(state="normal", text="분석하기")

        self.fetched_video_data = data

        # Unpack / Show components
        self.details_frame.pack(fill="x", padx=15, pady=15)
        self.download_btn.pack(fill="x", padx=20, pady=(0, 20))

        # Fill Metadata
        self.title_val_label.configure(text=data['title'])
        self.uploader_label.configure(text=f"업로더: {data['uploader']}")
        self.duration_label.configure(text=f"재생 시간: {data['duration']}")

        # Set Thumbnail
        if data['thumbnail']:
            # Resize image cleanly to standard width 200, height 120
            img = data['thumbnail'].resize((200, 120), Image.Resampling.LANCEZOR)
            self.thumbnail_tk = ImageTk.PhotoImage(img)
            self.thumbnail_label.configure(image=self.thumbnail_tk, text="")
        else:
            self.thumbnail_label.configure(image=None, text="미리보기 없음")

    def _on_fetch_error(self, err_msg):
        self.loading_label.pack_forget()
        self.placeholder_label.pack(expand=True)
        self.fetch_btn.configure(state="normal", text="분석하기")
        messagebox.showerror("분석 오류", f"동영상 정보를 가져오지 못했습니다:\n{err_msg}")

    def _start_download(self):
        if not self.fetched_video_data:
            return

        url = self.url_entry.get().strip()
        format_choice_korean = self.format_combo.get()

        # Map Korean selections to backend ytdl options
        format_translation_map = {
            "최고 화질 (자동 병합)": "Best Quality",
            "2160p (4K 초고화질)": "2160p (4K)",
            "1440p (2K 고화질)": "1440p (2K)",
            "1080p (Full HD 화질)": "1080p (Full HD)",
            "720p (HD 화질)": "720p (HD)",
            "480p 일반 화질": "480p",
            "오디오만 추출 (MP3 고음질)": "Audio Only (MP3)"
        }
        format_choice = format_translation_map.get(format_choice_korean, "Best Quality")

        # Alert if FFmpeg is needed but missing
        is_audio = format_choice == "Audio Only (MP3)"
        is_high_quality = format_choice in ["2160p (4K)", "1440p (2K)", "1080p (Full HD)"]
        
        if (is_audio or is_high_quality) and not is_ffmpeg_installed():
            proceed = messagebox.askyesno(
                "FFmpeg 경고",
                "FFmpeg가 설치되어 있지 않습니다.\n"
                "• 오디오(MP3) 추출이 실패합니다.\n"
                "• 고화질 비디오는 소리가 나지 않거나 비디오/오디오 병합(Muxing)이 실패할 수 있습니다.\n\n"
                "그래도 FFmpeg 없이 다운로드를 계속 진행하시겠습니까?"
            )
            if not proceed:
                return

        # Prepare GUI for downloading state
        self.download_btn.configure(state="disabled", text="다운로드 중...")
        self.fetch_btn.configure(state="disabled")
        self.url_entry.configure(state="disabled")
        self.format_combo.configure(state="disabled")
        self.folder_btn.configure(state="disabled")

        self.progress_frame.pack(fill="x", padx=15, pady=(0, 15))
        self.progress_bar.set(0)
        self.percent_label.configure(text="0%", text_color=self.color_primary)
        self.speed_label.configure(text="다운로드 속도: --")
        self.eta_label.configure(text="남은 시간: --")

        # Async Download Call
        self.downloader.start_download_thread(
            url=url,
            format_choice=format_choice,
            output_path=self.download_folder,
            progress_cb=self._on_download_progress,
            finish_cb=self._on_download_finished,
            error_cb=self._on_download_error
        )

    def _on_download_progress(self, progress_data):
        """
        Called in real-time by the downloading thread's hook.
        Safe for Tkinter mainloop because progress_cb variables are just configured.
        """
        def update_gui():
            if progress_data['status'] == 'downloading':
                percent = progress_data['percent']
                self.progress_bar.set(percent / 100.0)
                self.percent_label.configure(text=f"{percent:.1f}%")
                self.speed_label.configure(text=f"다운로드 속도: {progress_data['speed']}")
                self.eta_label.configure(text=f"남은 시간: {progress_data['eta']}")
            elif progress_data['status'] == 'merging':
                self.progress_bar.configure(progress_color=self.color_accent)
                self.progress_bar.set(1.0)
                self.percent_label.configure(text="변환 및 병합 중...", text_color=self.color_accent)
                self.speed_label.configure(text="FFmpeg를 활용한 포맷 인코딩/병합 작업 진행 중...")
                self.eta_label.configure(text="거의 완료됨")

        self.after(0, update_gui)

    def _on_download_finished(self):
        def finalize():
            self.progress_bar.configure(progress_color=self.color_success)
            self.percent_label.configure(text="성공!", text_color=self.color_success)
            self.speed_label.configure(text="다운로드 및 변환 완료")
            self.eta_label.configure(text="")
            
            messagebox.showinfo("성공", "동영상이 정상적으로 다운로드되었습니다!")
            
            # Reset UI controls
            self.download_btn.configure(state="normal", text="다운로드 시작")
            self.fetch_btn.configure(state="normal")
            self.url_entry.configure(state="normal")
            self.format_combo.configure(state="normal")
            self.folder_btn.configure(state="normal")

        self.after(0, finalize)

    def _on_download_error(self, error_msg):
        def handle_error():
            self.progress_bar.configure(progress_color=self.color_alert)
            self.percent_label.configure(text="에러", text_color=self.color_alert)
            self.speed_label.configure(text="다운로드 실패")
            
            messagebox.showerror("다운로드 실패", f"다운로드 프로세스 중 오류가 발생했습니다:\n{error_msg}")
            
            # Reset UI controls
            self.download_btn.configure(state="normal", text="다운로드 시작")
            self.fetch_btn.configure(state="normal")
            self.url_entry.configure(state="normal")
            self.format_combo.configure(state="normal")
            self.folder_btn.configure(state="normal")

        self.after(0, handle_error)

if __name__ == "__main__":
    app = YouTubeDCPApp()
    app.mainloop()
