import os
import json
import whisper
import librosa
import torch
import numpy as np
from pydub import AudioSegment
from static_ffmpeg import add_paths

# Add ffmpeg to the system path automatically
add_paths()


def compute_hnr(y, sr):
    """Compute Harmonic-to-Noise Ratio using harmonic/percussive decomposition."""
    try:
        y_harmonic, y_percussive = librosa.effects.hpss(y)
        harmonic_energy = np.sum(y_harmonic ** 2)
        noise_energy = np.sum(y_percussive ** 2)
        if noise_energy < 1e-10:
            return 30.0  # Very clean harmonic signal
        hnr = 10 * np.log10(harmonic_energy / noise_energy)
        return float(np.clip(hnr, -10, 40))
    except Exception:
        return 0.0


def normalize_score(value, low, high):
    """Normalize a value to [0, 1] range given low/high bounds."""
    return float(np.clip((value - low) / (high - low + 1e-10), 0, 1))


def classify_segment(speech_score, has_rhythm, rms_level):
    """Classify a segment based on multi-feature speech score."""
    if rms_level < 0.01:
        return "Silence / Ambiance"
    if speech_score > 0.70:
        return "Voix Pure"
    elif speech_score > 0.50 and has_rhythm:
        return "Chanson (Voix + Musique)"
    elif speech_score > 0.40:
        return "Voix avec Fond Musical"
    elif speech_score < 0.30 and has_rhythm:
        return "Musique Instrumentale"
    elif speech_score < 0.30:
        return "Silence / Ambiance"
    else:
        return "Audio Mixte"


def format_timestamp(seconds):
    """Format seconds into MM:SS.ms format."""
    mins = int(seconds // 60)
    secs = seconds % 60
    return f"{mins:02d}:{secs:05.2f}"


def analyze_audio(input_file, output_folder="output"):
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    # ─────────────────────────────────────────────────────────
    # 1. Transcription using Whisper (upgraded to 'small' model)
    # ─────────────────────────────────────────────────────────
    print(f"--- Loading Whisper model (small) ---")
    model = whisper.load_model("small")

    print(f"--- Transcribing {input_file} (Format: {os.path.splitext(input_file)[1]}) ---")
    result = model.transcribe(
        input_file,
        verbose=False,
        word_timestamps=True,
        condition_on_previous_text=True,
    )

    segments = result['segments']
    text = result['text']
    language = result.get('language', 'unknown')

    # ─────────────────────────────────────────────────────────
    # 2. Extract detailed word-level transcription
    # ─────────────────────────────────────────────────────────
    detailed_words = []
    for seg in segments:
        for word_info in seg.get('words', []):
            detailed_words.append({
                "word": word_info['word'].strip(),
                "start": round(word_info['start'], 3),
                "end": round(word_info['end'], 3),
                "probability": round(word_info.get('probability', 0), 4),
                "timestamp": f"[{format_timestamp(word_info['start'])} → {format_timestamp(word_info['end'])}]"
            })

    # Build formatted transcription with timestamps
    formatted_lines = []
    for seg in segments:
        start_ts = format_timestamp(seg['start'])
        end_ts = format_timestamp(seg['end'])
        seg_text = seg['text'].strip()
        if seg_text:
            formatted_lines.append(f"[{start_ts} → {end_ts}]  {seg_text}")

    formatted_transcription = "\n".join(formatted_lines)

    # Language confidence
    lang_probs = result.get('language', 'unknown')

    audio_info = {
        "file_name": os.path.basename(input_file),
        "language": language,
        "overall_summary": "",
        "segments": [],
        "transcription": text.strip(),
        "formatted_transcription": formatted_transcription,
        "words": detailed_words,
        "word_count": len(detailed_words),
        "paths": {
            "vocal_isolated": "",
            "music_isolated": ""
        }
    }

    # ─────────────────────────────────────────────────────────
    # 3. Load audio for feature analysis
    # ─────────────────────────────────────────────────────────
    print("--- Analyzing audio features ---")
    y, sr = librosa.load(input_file, sr=None)
    total_duration = librosa.get_duration(y=y, sr=sr)

    # Global features
    global_tempo, _ = librosa.beat.beat_track(y=y, sr=sr)
    global_tempo = float(global_tempo)
    global_hnr = compute_hnr(y, sr)

    speech_duration = 0
    music_duration = 0
    silence_duration = 0

    # ─────────────────────────────────────────────────────────
    # 4. Multi-feature analysis per segment
    # ─────────────────────────────────────────────────────────
    print("--- Classifying segments with multi-feature scoring ---")
    for seg in segments:
        start_sample = int(seg['start'] * sr)
        end_sample = int(seg['end'] * sr)
        segment_y = y[start_sample:end_sample]
        seg_duration = seg['end'] - seg['start']

        # Skip very short segments
        if len(segment_y) < 512:
            continue

        # ── Feature extraction ──
        # 1. Whisper confidence
        whisper_score = 1.0 - seg['no_speech_prob']

        # 2. Zero Crossing Rate (higher = more like speech)
        zcr = float(np.mean(librosa.feature.zero_crossing_rate(y=segment_y)))
        zcr_score = normalize_score(zcr, 0.02, 0.15)

        # 3. Spectral Flatness (higher = noise/speech, lower = tonal/music)
        flatness = float(np.mean(librosa.feature.spectral_flatness(y=segment_y)))
        flatness_score = normalize_score(flatness, 0.001, 0.05)

        # 4. RMS Energy (voice activity detection)
        rms = float(np.mean(librosa.feature.rms(y=segment_y)))
        rms_score = normalize_score(rms, 0.005, 0.1)

        # 5. Spectral Centroid (speech generally 1000-4000 Hz)
        centroid = float(np.mean(librosa.feature.spectral_centroid(y=segment_y, sr=sr)))
        centroid_score = normalize_score(centroid, 500, 4000)

        # 6. Harmonic-to-Noise Ratio (music = higher harmonics)
        hnr = compute_hnr(segment_y, sr)
        # Invert HNR: high HNR = music, so low hnr_score = music
        hnr_score = 1.0 - normalize_score(hnr, 0, 20)

        # 7. Local tempo detection
        try:
            local_tempo, _ = librosa.beat.beat_track(y=segment_y, sr=sr)
            local_tempo = float(local_tempo)
        except Exception:
            local_tempo = 0.0
        has_rhythm = 50 < local_tempo < 200

        # ── Weighted speech score ──
        speech_score = (
            0.30 * whisper_score +
            0.20 * zcr_score +
            0.15 * flatness_score +
            0.15 * rms_score +
            0.10 * centroid_score +
            0.10 * hnr_score
        )

        # ── Classification ──
        label = classify_segment(speech_score, has_rhythm, rms)

        seg_info = {
            "start": round(seg['start'], 2),
            "end": round(seg['end'], 2),
            "duration": round(seg_duration, 2),
            "label": label,
            "text": seg['text'].strip(),
            "speech_score": round(speech_score, 4),
            "confidence": round(whisper_score, 4),
            "features": {
                "zcr": round(zcr, 5),
                "spectral_flatness": round(flatness, 5),
                "spectral_centroid": round(centroid, 1),
                "rms_energy": round(rms, 5),
                "hnr": round(hnr, 2),
                "local_tempo": round(local_tempo, 1),
                "has_rhythm": has_rhythm
            }
        }
        audio_info["segments"].append(seg_info)

        # Accumulate durations
        if "Voix" in label or "Chanson" in label:
            speech_duration += seg_duration
        if "Musique" in label or "Chanson" in label:
            music_duration += seg_duration
        if "Silence" in label:
            silence_duration += seg_duration

    # ─────────────────────────────────────────────────────────
    # 5. Overall summary with higher precision
    # ─────────────────────────────────────────────────────────
    music_ratio = music_duration / total_duration if total_duration > 0 else 0
    speech_ratio = speech_duration / total_duration if total_duration > 0 else 0
    silence_ratio = silence_duration / total_duration if total_duration > 0 else 0

    if music_ratio > 0.7 and speech_ratio < 0.2:
        audio_info["overall_summary"] = "🎵 Musique Instrumentale Dominante"
    elif speech_ratio > 0.7 and music_ratio < 0.15:
        audio_info["overall_summary"] = "🗣️ Voix Claire / Podcast"
    elif "Chanson" in str([s['label'] for s in audio_info["segments"]]):
        chanson_count = sum(1 for s in audio_info["segments"] if "Chanson" in s['label'])
        total_count = len(audio_info["segments"])
        if chanson_count / total_count > 0.3:
            audio_info["overall_summary"] = "🎤 Chanson (Voix + Musique)"
        else:
            audio_info["overall_summary"] = "🎙️ Voix avec Fond Musical"
    elif music_ratio > 0.3:
        audio_info["overall_summary"] = "🎙️ Fond Musical avec Parole"
    elif silence_ratio > 0.5:
        audio_info["overall_summary"] = "🔇 Principalement du Silence"
    else:
        audio_info["overall_summary"] = "📻 Audio Mixte"

    audio_info["metrics"] = {
        "total_duration": round(total_duration, 2),
        "global_tempo": round(global_tempo, 1),
        "global_hnr": round(global_hnr, 2),
        "music_ratio": round(music_ratio, 3),
        "speech_ratio": round(speech_ratio, 3),
        "silence_ratio": round(silence_ratio, 3),
        "total_segments": len(audio_info["segments"]),
        "word_count": len(detailed_words),
        "avg_word_confidence": round(
            np.mean([w['probability'] for w in detailed_words]) if detailed_words else 0, 4
        )
    }

    # ─────────────────────────────────────────────────────────
    # 6. Source Separation status
    # ─────────────────────────────────────────────────────────
    print("--- Source separation status: Simulated (Limited by Python compatibility) ---")

    # ─────────────────────────────────────────────────────────
    # 7. Save JSON results
    # ─────────────────────────────────────────────────────────
    json_path = os.path.join(output_folder, "audio_analysis.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(audio_info, f, indent=4, ensure_ascii=False)

    print(f"--- Analysis completed. Results saved in {json_path} ---")
    print(f"    Detected: {audio_info['overall_summary']}")
    print(f"    Words: {len(detailed_words)} | Segments: {len(audio_info['segments'])}")
    print(f"    Speech: {round(speech_ratio*100)}% | Music: {round(music_ratio*100)}% | Silence: {round(silence_ratio*100)}%")

    return audio_info


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python analyze_audio.py <audio_file_path>")
    else:
        analyze_audio(sys.argv[1])
