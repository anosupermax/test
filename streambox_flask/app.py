from flask import Flask, render_template, request
import yt_dlp

app = Flask(__name__)

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/search', methods=['POST'])
def search():
    query = request.form.get('query')

    ydl_opts = {
        'quiet': True,
        'extract_flat': True,
        'skip_download': True
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        results = ydl.extract_info(f"ytsearch12:{query}", download=False)

    videos = []
    for entry in results.get("entries", []):
        videos.append({
            "title": entry.get("title"),
            "video_id": entry.get("id"),
            "thumbnail": entry.get("thumbnail")
        })

    return render_template("results.html", videos=videos, query=query)

if __name__ == "__main__":
    app.run(debug=True)