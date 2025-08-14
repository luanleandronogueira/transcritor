import os, shutil, math, torch, whisper, getpass
import customtkinter as ctk
import tkinter
from tkinter import filedialog
from pydub import AudioSegment
import yt_dlp

# Função utilitária para salvar o arquivo em uploads
def salvar_arquivo_origem_para_upload(origem, pasta="uploads"):
    os.makedirs(pasta, exist_ok=True)
    nome = os.path.basename(origem)
    destino = os.path.join(pasta, nome)
    shutil.copy2(origem, destino)
    return destino

class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("System")
        ctk.set_default_color_theme("blue")
        self.title("Transcritor - CustomTkinter")
        self.geometry("700x420")

        container = ctk.CTkFrame(self, corner_radius=12)
        container.pack(fill="both", expand=True, padx=16, pady=16)
        container.grid_columnconfigure(1, weight=1)

        # === Bloco URL ===
        frame_url = ctk.CTkFrame(container)
        frame_url.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        frame_url.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(frame_url, text="URL", font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.url_entry = ctk.CTkEntry(frame_url, placeholder_text="https://...")
        self.url_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        ctk.CTkButton(frame_url, text="Transcrever URL", command=self.on_transcrever).grid(row=0, column=2, padx=5, pady=5)

        # === Bloco Upload ===
        frame_upload = ctk.CTkFrame(container)
        frame_upload.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 10))
        frame_upload.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(frame_upload, text="Arquivo de áudio", font=("Arial", 14, "bold")).grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.file_entry = ctk.CTkEntry(frame_upload, placeholder_text="Nenhum arquivo...", state="disabled")
        self.file_entry.grid(row=0, column=1, sticky="ew", padx=5, pady=5)
        ctk.CTkButton(frame_upload, text="Escolher arquivo", command=self.choose_file).grid(row=0, column=2, padx=5, pady=5)

        ctk.CTkButton(frame_upload, text="Iniciar Transcrição", command=self.iniciar_transcricao).grid(row=1, column=2, padx=5, pady=5)

        # Barra de progresso
        self.progress_bar = ctk.CTkProgressBar(container)
        self.progress_bar.grid(row=3, column=0, columnspan=3, sticky="ew", pady=10)
        self.progress_bar.set(0)

        # Status
        self.status = ctk.CTkLabel(container, text="", text_color="gray")
        self.status.grid(row=4, column=0, columnspan=3, sticky="w", pady=(10, 0))

        self.file_path = None

    def on_transcrever(self):
        url = self.url_entry.get().strip()
        if not url:
            self.status.configure(text="Insira uma URL válida!", text_color="red")
            return

        self.status.configure(text="Baixando áudio do vídeo...", text_color="blue")
        self.update()

        temp_video_dir = "temp_video"
        os.makedirs(temp_video_dir, exist_ok=True)

        # Garantir extensão correta no outtmpl
        audio_path = os.path.join(temp_video_dir, "video_audio.%(ext)s")

        ydl_opts = {
            'format': 'bestaudio/best',
            'outtmpl': audio_path,
            'quiet': True,
            'no_warnings': True,
            'postprocessors': [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }],
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        # Encontrar arquivo baixado (mp3)
        for f in os.listdir(temp_video_dir):
            if f.lower().endswith('.mp3'):
                audio_file_path = os.path.join(temp_video_dir, f)
                self.transcrever_arquivo(audio_file_path)
                break

        # Remover a pasta inteira mesmo que ainda tenha arquivos
        if os.path.exists(temp_video_dir):
            shutil.rmtree(temp_video_dir)

    def choose_file(self):
        tipos = [("Áudio", "*.wav;*.mp3;*.m4a;*.flac;*.aac;*.ogg"), ("Todos", "*.*")]
        caminho = filedialog.askopenfilename(title="Selecione um áudio", filetypes=tipos)
        if caminho:
            self.file_path = caminho
            self.file_entry.configure(state="normal")
            self.file_entry.delete(0, "end")
            self.file_entry.insert(0, caminho)
            self.file_entry.configure(state="disabled")
            self.status.configure(text=f"Selecionado: {caminho}")

    def iniciar_transcricao(self):
        if not self.file_path:
            self.status.configure(text="Nenhum arquivo selecionado!", text_color="red")
            return
        destino = salvar_arquivo_origem_para_upload(self.file_path)
        self.transcrever_arquivo(destino)

    def transcrever_arquivo(self, caminho_audio):
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = whisper.load_model("small", device=device)

        audio = AudioSegment.from_file(caminho_audio)
        chunk_ms = 10 * 60 * 1000
        total_chunks = math.ceil(len(audio) / chunk_ms)
        partes = []

        temp_dir = "temp_chunks"
        os.makedirs(temp_dir, exist_ok=True)

        for i in range(total_chunks):
            start, end = i * chunk_ms, min((i + 1) * chunk_ms, len(audio))
            chunk_path = os.path.join(temp_dir, f"chunk_{i}.wav")
            audio[start:end].export(chunk_path, format="wav")

            result = model.transcribe(chunk_path, fp16=(device == "cuda"), language="pt")
            partes.append(result["text"].strip())

            progress = (i + 1) / total_chunks
            self.progress_bar.set(progress)
            self.status.configure(text=f"Pedaço {i+1}/{total_chunks} transcrito...")
            self.update_idletasks()

        txt_final = "\n".join(partes)
        user = getpass.getuser()
        pasta_downloads = os.path.join("C:/Users", user, "Downloads")
        os.makedirs(pasta_downloads, exist_ok=True)
        nome_txt = os.path.splitext(os.path.basename(caminho_audio))[0] + "_transcricao.txt"
        caminho_txt = os.path.join(pasta_downloads, nome_txt)

        # Salva TXT
        with open(caminho_txt, "w", encoding="utf-8") as f:
            f.write(txt_final)

        # Remove a pasta temp_chunks com segurança
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)

        self.progress_bar.set(1)
        self.status.configure(text=f"✅ Transcrição concluída! Salvo em: {caminho_txt}", text_color="green")

if __name__ == "__main__":
    app = App()
    app.mainloop()
