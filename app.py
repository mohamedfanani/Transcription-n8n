import gradio as gr
import os
import json
from analyze_audio import analyze_audio

# Custom CSS for a premium look
custom_css = """
.container { max-width: 1200px; margin: auto; padding-top: 2rem; }
.header { text-align: center; margin-bottom: 2rem; }
.status-badge { 
    display: inline-block; 
    padding: 8px 20px; 
    border-radius: 50px; 
    font-weight: 700; 
    font-size: 1.1em;
    margin-bottom: 12px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.15);
    letter-spacing: 0.5px;
}
.voice-badge { background: linear-gradient(135deg, #10b981, #059669); color: white; border: none; }
.music-badge { background: linear-gradient(135deg, #3b82f6, #2563eb); color: white; border: none; }
.mixed-badge { background: linear-gradient(135deg, #f59e0b, #d97706); color: white; border: none; }
.silence-badge { background: linear-gradient(135deg, #6b7280, #4b5563); color: white; border: none; }

.result-card { 
    padding: 24px; 
    border-radius: 16px; 
    background: #ffffff; 
    box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
    border: 1px solid #f3f4f6;
    transition: transform 0.2s ease;
}
.dark .result-card {
    background: #1f2937;
    border-color: #374151;
}
.metric-box {
    background: #f9fafb;
    padding: 14px;
    border-radius: 10px;
    text-align: center;
    border: 1px solid #e5e7eb;
}
.dark .metric-box { background: #374151; border-color: #4b5563; }

.feature-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-top: 12px;
}
.feature-item {
    background: #f0f9ff;
    padding: 8px 10px;
    border-radius: 8px;
    text-align: center;
    font-size: 0.85em;
    border: 1px solid #dbeafe;
}
.dark .feature-item { background: #1e3a5f; border-color: #2563eb; }

#copy-btn {
    background: #4f46e5;
    color: white;
    font-weight: bold;
}
"""


def ui_analyze_audio(audio_path):
    if audio_path is None:
        return "Veuillez charger un fichier ou enregistrer un message.", None, None, "", None

    try:
        output_folder = "output"
        info = analyze_audio(audio_path, output_folder)

        summary = info.get("overall_summary", "Inconnu")
        transcription = info.get("formatted_transcription", info.get("transcription", ""))
        language = info.get("language", "Inconnu")
        metrics = info.get("metrics", {})
        segments = info.get("segments", [])
        words = info.get("words", [])

        # Determine badge class
        badge_class = "mixed-badge"
        if "Musique Instrumentale" in summary:
            badge_class = "music-badge"
        elif "Voix" in summary or "Podcast" in summary:
            badge_class = "voice-badge"
        elif "Chanson" in summary:
            badge_class = "mixed-badge"
        elif "Silence" in summary:
            badge_class = "silence-badge"

        total_dur = metrics.get("total_duration", 0)
        g_tempo = metrics.get("global_tempo", 0)
        g_hnr = metrics.get("global_hnr", 0)
        music_pct = int(metrics.get("music_ratio", 0) * 100)
        speech_pct = int(metrics.get("speech_ratio", 0) * 100)
        silence_pct = int(metrics.get("silence_ratio", 0) * 100)
        word_count = metrics.get("word_count", 0)
        avg_conf = metrics.get("avg_word_confidence", 0)
        total_segs = metrics.get("total_segments", 0)

        # Format results for UI
        html_summary = f"""
        <div class="result-card">
            <span class="status-badge {badge_class}">{summary}</span>
            
            <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; margin-top: 14px;">
                <div class="metric-box">🌍 <b>Langue</b><br>{language.upper()}</div>
                <div class="metric-box">⏱️ <b>Durée</b><br>{round(total_dur, 1)}s</div>
                <div class="metric-box">🎵 <b>Tempo</b><br>{g_tempo} BPM</div>
                <div class="metric-box">📊 <b>HNR</b><br>{g_hnr} dB</div>
            </div>
            
            <div style="display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-top: 10px;">
                <div class="metric-box">📝 <b>Mots</b><br>{word_count}</div>
                <div class="metric-box">🎯 <b>Confiance</b><br>{round(avg_conf * 100, 1)}%</div>
                <div class="metric-box">🧩 <b>Segments</b><br>{total_segs}</div>
            </div>

            <div style="margin-top: 20px;">
                <div style="display: flex; justify-content: space-between; margin-bottom: 8px;">
                    <span style="font-weight: 600; font-size: 0.9em;">Balance Audio</span>
                    <span style="font-size: 0.8em; color: #6b7280;">Voix • Musique • Silence</span>
                </div>
                <div style="display: flex; height: 14px; border-radius: 7px; overflow: hidden; background: #eee;">
                    <div style="width: {speech_pct}%; background: linear-gradient(90deg, #10b981, #34d399);" title="Voix: {speech_pct}%"></div>
                    <div style="width: {music_pct}%; background: linear-gradient(90deg, #3b82f6, #60a5fa);" title="Musique: {music_pct}%"></div>
                    <div style="width: {silence_pct}%; background: linear-gradient(90deg, #9ca3af, #d1d5db);" title="Silence: {silence_pct}%"></div>
                </div>
                <div style="display: flex; justify-content: space-between; font-size: 0.85em; margin-top: 8px;">
                    <span style="color: #059669;">🗣️ Voix: {speech_pct}%</span>
                    <span style="color: #2563eb;">🎸 Musique: {music_pct}%</span>
                    <span style="color: #6b7280;">🔇 Silence: {silence_pct}%</span>
                </div>
            </div>
        </div>
        """

        # Prepare segment data for Table (enriched with speech score and features)
        segment_table = [
            [
                s['start'],
                s['end'],
                s['label'],
                round(s.get('speech_score', 0) * 100, 1),
                s['text']
            ]
            for s in segments
        ]

        return html_summary, info, os.path.join(output_folder, "audio_analysis.json"), transcription, segment_table

    except Exception as e:
        import traceback
        traceback.print_exc()
        return f'<div class="result-card" style="border-color: #f87171;"><h3>❌ Erreur</h3><p>{str(e)}</p></div>', None, None, "", None


# Build Gradio Interface
with gr.Blocks(title="Climatrack Audio Intelligence") as demo:
    with gr.Column(elem_classes=["container"]):
        gr.Markdown("""
        <div class="header">
            <h1>🎧 Climatrack Audio Intelligence</h1>
            <p>Analyse avancée multi-features • Transcription détaillée avec timestamps • Détection voix/musique/silence</p>
        </div>
        """)

        with gr.Row():
            with gr.Column(scale=1):
                audio_input = gr.Audio(
                    label="Entrée Audio (ogg, mp3, wav, etc.)",
                    type="filepath",
                    sources=["upload", "microphone"]
                )
                analyze_btn = gr.Button("🚀 Démarrer l'Analyse", variant="primary", scale=1)

            with gr.Column(scale=2):
                with gr.Tabs() as tabs:
                    with gr.TabItem("📊 Résumé"):
                        output_html = gr.HTML("<p style='text-align: center; color: #6b7280; padding: 20px;'>En attente d'analyse...</p>")

                    with gr.TabItem("📝 Transcription"):
                        gr.Markdown("*Transcription détaillée avec timestamps par segment :*")
                        output_text = gr.Textbox(
                            label=None,
                            placeholder="La transcription détaillée avec timestamps apparaîtra ici...",
                            lines=15,
                            interactive=False
                        )

                    with gr.TabItem("📋 Segments"):
                        output_segments = gr.Dataframe(
                            headers=["Début (s)", "Fin (s)", "Type", "Score Voix (%)", "Texte"],
                            datatype=["number", "number", "str", "number", "str"],
                            interactive=False
                        )

                    with gr.TabItem("⚙️ Données JSON"):
                        output_json = gr.JSON(label="Données brutes complètes")
                        output_file = gr.File(label="Télécharger le rapport JSON")

    # Connect components
    analyze_btn.click(
        fn=ui_analyze_audio,
        inputs=audio_input,
        outputs=[output_html, output_json, output_file, output_text, output_segments]
    )

    gr.Markdown("""
    <p style="text-align: center; margin-top: 2rem; color: #9ca3af; font-size: 0.8em;">
        Propulsé par Whisper AI (small) & Librosa Multi-Feature Analysis • FFmpeg Requis
    </p>
    """)

if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft(), css=custom_css)
