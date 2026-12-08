import React, { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  ImagePlus,
  Languages,
  Loader2,
  MapPin,
  Mic,
  Send,
  Sparkles,
  Square,
  Trash2,
  Upload,
} from "lucide-react";
import { apiUrl, sahayakApi } from "../services/api";
import { useSahayak } from "../context/SahayakContext";
import { ActionCardList } from "../components/ActionCardList";
import { Emergency112Banner, PriorityBadge, SimulatedPill } from "../components/StatusBadges";
import { VerificationPanel } from "../components/VerificationPanel";
import type { DemoSample, IncidentRecord } from "../types/sahayak";

const PROCESSING_STEPS = [
  "Understanding user intent",
  "Extracting information",
  "Analysing context",
  "Checking available evidence",
  "Structuring incident data",
  "Generating an action plan",
];

function createSampleFloodImageBlob(): Promise<Blob> {
  return new Promise((resolve) => {
    const canvas = document.createElement("canvas");
    canvas.width = 640;
    canvas.height = 360;
    const ctx = canvas.getContext("2d");
    if (ctx) {
      ctx.fillStyle = "#e2e8f0";
      ctx.fillRect(0, 0, 640, 360);
      ctx.fillStyle = "#475569";
      ctx.fillRect(0, 190, 640, 170);
      ctx.fillStyle = "#0284c7";
      ctx.globalAlpha = 0.35;
      ctx.fillRect(0, 215, 640, 22);
      ctx.fillRect(0, 265, 640, 18);
      ctx.globalAlpha = 1;
      ctx.fillStyle = "#0f172a";
      ctx.font = "bold 20px sans-serif";
      ctx.fillText("SIMULATED FIELD PHOTO: KOLKATA WATERLOGGING", 24, 58);
      ctx.font = "15px sans-serif";
      ctx.fillStyle = "#334155";
      ctx.fillText("Knee-to-waist floodwater at College Street intersection", 24, 92);
    }
    canvas.toBlob((blob) => resolve(blob || new Blob(["demo"], { type: "image/png" })), "image/png");
  });
}

export const CreateIncidentPage: React.FC = () => {
  const { setSelectedIncident, refreshData, announce } = useSahayak();

  const [language, setLanguage] = useState<"auto" | "en" | "bn" | "hi">("auto");
  const [textInput, setTextInput] = useState("");
  const [voiceTranscript, setVoiceTranscript] = useState("");
  const [address, setAddress] = useState("");
  const [city, setCity] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [isSimulatedSample, setIsSimulatedSample] = useState(false);

  const [images, setImages] = useState<Array<{ file: File; previewUrl: string }>>([]);
  const [documents, setDocuments] = useState<File[]>([]);
  const [audioFiles, setAudioFiles] = useState<File[]>([]);
  const [samples, setSamples] = useState<DemoSample[]>([]);

  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const [analyzing, setAnalyzing] = useState(false);
  const [activeStageIdx, setActiveStageIdx] = useState<number>(-1);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<IncidentRecord | null>(null);

  const [clarifications, setClarifications] = useState<Record<string, string>>({});
  const [updatingClarif, setUpdatingClarif] = useState(false);

  useEffect(() => {
    sahayakApi
      .getDemoSamples()
      .then((res) => setSamples(res.samples))
      .catch(() => {});
  }, []);

  const handleImageFiles = (files: FileList | null) => {
    if (!files) return;
    const next = Array.from(files).map((file) => ({
      file,
      previewUrl: URL.createObjectURL(file),
    }));
    setImages((prev) => [...prev, ...next]);
  };

  const handleDocumentFiles = (files: FileList | null) => {
    if (!files) return;
    setDocuments((prev) => [...prev, ...Array.from(files)]);
  };

  const handleAudioUpload = async (files: FileList | null) => {
    if (!files || !files[0]) return;
    const file = files[0];
    setAudioFiles((prev) => [...prev, file]);
    setTranscribing(true);
    try {
      const res = await sahayakApi.transcribeAudio(file, file.name, language);
      setVoiceTranscript((prev) => (prev ? `${prev}\n${res.transcript}` : res.transcript));
      announce("Audio transcribed and ready for editing.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audio transcription failed");
    } finally {
      setTranscribing(false);
    }
  };

  const startRecording = async () => {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };
      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: "audio/webm" });
        const recordedFile = new File([blob], `mic_recording_${Date.now()}.webm`, { type: "audio/webm" });
        setAudioFiles((prev) => [...prev, recordedFile]);
        setTranscribing(true);
        try {
          const res = await sahayakApi.transcribeAudio(blob, recordedFile.name, language);
          setVoiceTranscript((prev) => (prev ? `${prev}\n${res.transcript}` : res.transcript));
        } catch (err) {
          setError(err instanceof Error ? err.message : "Transcription failed");
        } finally {
          setTranscribing(false);
        }
      };
      recorderRef.current = mr;
      mr.start();
      setRecording(true);
    } catch {
      setError("Microphone access unavailable or denied. You can upload an audio file or load a demo voice transcript.");
    }
  };

  const stopRecording = () => {
    recorderRef.current?.stop();
    setRecording(false);
  };

  const loadSample = async (sample: DemoSample) => {
    setError(null);
    setLanguage(sample.language);
    setVoiceTranscript(sample.voice_transcript);
    setTextInput(sample.text);
    setAddress(sample.address);
    setCity(sample.city);
    setLatitude(String(sample.latitude));
    setLongitude(String(sample.longitude));
    setIsSimulatedSample(true);

    const imgBlob = await createSampleFloodImageBlob();
    const imgFile = new File([imgBlob], "simulated_flood_scene.png", { type: "image/png" });
    setImages([{ file: imgFile, previewUrl: URL.createObjectURL(imgFile) }]);

    if (sample.sample_pdf_url) {
      try {
        const res = await fetch(apiUrl(sample.sample_pdf_url));
        if (res.ok) {
          const pdfBlob = await res.blob();
          const pdfFile = new File([pdfBlob], "sample_medical_history_demo.pdf", {
            type: "application/pdf",
          });
          setDocuments([pdfFile]);
        }
      } catch {
        // Optional if offline
      }
    } else {
      setDocuments([]);
    }
    announce(`Loaded demonstration sample: ${sample.title}`);
  };

  const handleAnalyze = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setAnalyzing(true);
    setActiveStageIdx(0);

    const timer = window.setInterval(() => {
      setActiveStageIdx((prev) => (prev < 4 ? prev + 1 : prev));
    }, 380);

    try {
      const fd = new FormData();
      fd.append("text", textInput);
      fd.append("voice_transcript", voiceTranscript);
      fd.append("language", language);
      if (address.trim()) fd.append("address", address.trim());
      if (city.trim()) fd.append("city", city.trim());
      if (latitude.trim()) fd.append("latitude", latitude.trim());
      if (longitude.trim()) fd.append("longitude", longitude.trim());
      fd.append("is_simulated", String(isSimulatedSample));

      images.forEach((img) => fd.append("images", img.file));
      documents.forEach((doc) => fd.append("documents", doc));
      audioFiles.forEach((aud) => fd.append("audio_files", aud));

      const analyzed = await sahayakApi.analyzeMultimodal(fd);
      setActiveStageIdx(5);
      setResult(analyzed);
      setSelectedIncident(analyzed);
      setClarifications({});
      announce(`Incident ${analyzed.incident_id} analyzed with priority ${analyzed.priority}`);
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to analyze multimodal inputs.");
    } finally {
      window.clearInterval(timer);
      setAnalyzing(false);
    }
  };

  const submitClarifications = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!result) return;
    setUpdatingClarif(true);
    try {
      const updated = await sahayakApi.updateIncident(result.incident_id, {
        clarifications,
        reanalyze: true,
      });
      setResult(updated);
      setSelectedIncident(updated);
      setClarifications({});
      announce("Incident re-analyzed with your clarification details.");
      await refreshData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit clarification.");
    } finally {
      setUpdatingClarif(false);
    }
  };

  return (
    <div className="space-y-6">
      <Emergency112Banner />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Multimodal Incident Intake</h1>
          <p className="text-sm text-slate-600">
            Combine voice recordings (Bengali, Hindi, English), scene photos, medical PDFs, and field notes in one report.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          {samples.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => loadSample(s)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-800 shadow-sm hover:bg-slate-50"
            >
              <Sparkles className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
              Load Sample: {s.title.split("(")[0].trim()}
            </button>
          ))}
        </div>
      </div>

      {isSimulatedSample && (
        <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-100 px-4 py-2 text-xs text-slate-700">
          <SimulatedPill label="DEMONSTRATION SAMPLE LOADED" />
          <span>Inputs pre-filled from simulated emergency scenario for verification.</span>
        </div>
      )}

      {error && (
        <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      <form onSubmit={handleAnalyze} className="space-y-6">
        <div className="grid gap-6 lg:grid-cols-2">
          {/* A. Voice Input */}
          <section aria-labelledby="voice-heading" className="surface-card rounded-2xl p-5 space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Mic className="h-4 w-4 text-blue-700" aria-hidden="true" />
                <h2 id="voice-heading" className="text-sm font-bold text-slate-900">
                  A. Multilingual Voice Input (Bengali / Hindi / English)
                </h2>
              </div>
              <label className="flex items-center gap-1.5 text-xs text-slate-600">
                <Languages className="h-3.5 w-3.5 text-blue-700" aria-hidden="true" />
                <select
                  aria-label="Voice and text language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as "auto" | "en" | "bn" | "hi")}
                  className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs text-slate-900"
                >
                  <option value="auto">Auto-Detect</option>
                  <option value="bn">Bengali (বাংলা)</option>
                  <option value="hi">Hindi (हिन्दी)</option>
                  <option value="en">English</option>
                </select>
              </label>
            </div>

            <div className="flex flex-wrap gap-2.5">
              {!recording ? (
                <button
                  type="button"
                  onClick={startRecording}
                  className="inline-flex items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs font-semibold text-blue-800 hover:bg-blue-100"
                >
                  <Mic className="h-4 w-4" aria-hidden="true" />
                  Record Microphone
                </button>
              ) : (
                <button
                  type="button"
                  onClick={stopRecording}
                  className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-3.5 py-2 text-xs font-bold text-white animate-pulse"
                >
                  <Square className="h-3.5 w-3.5" aria-hidden="true" />
                  Stop Recording
                </button>
              )}

              <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100">
                <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                Upload Audio (.webm/.wav/.mp3)
                <input
                  type="file"
                  accept="audio/*"
                  className="sr-only"
                  onChange={(e) => handleAudioUpload(e.target.files)}
                />
              </label>

              {transcribing && (
                <span className="inline-flex items-center gap-1.5 text-xs text-blue-700">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  Transcribing...
                </span>
              )}
            </div>

            <div>
              <label htmlFor="voice-transcript-box" className="block text-xs font-medium text-slate-700 mb-1">
                Extracted / Editable Voice Transcript
              </label>
              <textarea
                id="voice-transcript-box"
                rows={3}
                value={voiceTranscript}
                onChange={(e) => setVoiceTranscript(e.target.value)}
                placeholder="Voice transcription appears here (editable before processing)..."
                className="w-full rounded-xl border border-slate-300 bg-white p-3 text-sm text-slate-900 placeholder-slate-400"
              />
            </div>
          </section>

          {/* B. Image Input */}
          <section aria-labelledby="image-heading" className="surface-card rounded-2xl p-5 space-y-4">
            <div className="flex items-center gap-2">
              <ImagePlus className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h2 id="image-heading" className="text-sm font-bold text-slate-900">
                B. Scene Photographs &amp; Screenshots
              </h2>
            </div>

            <label
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                handleImageFiles(e.dataTransfer.files);
              }}
              className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50/70 p-6 text-center hover:border-blue-400 hover:bg-blue-50/30"
            >
              <ImagePlus className="h-7 w-7 text-blue-700 mb-2" aria-hidden="true" />
              <span className="text-xs font-semibold text-slate-800">
                Drag &amp; drop photos/screenshots here, or click to browse
              </span>
              <span className="mt-1 text-[11px] text-slate-500">PNG, JPG, WEBP up to 10MB each</span>
              <input
                type="file"
                multiple
                accept="image/*"
                className="sr-only"
                onChange={(e) => handleImageFiles(e.target.files)}
              />
            </label>

            {images.length > 0 && (
              <div className="grid grid-cols-3 gap-2.5">
                {images.map((item, idx) => (
                  <div key={idx} className="relative overflow-hidden rounded-lg border border-slate-200 bg-slate-100">
                    <img
                      src={item.previewUrl}
                      alt={`Uploaded scene preview ${idx + 1}`}
                      className="h-20 w-full object-cover"
                    />
                    <button
                      type="button"
                      aria-label={`Remove image ${item.file.name}`}
                      onClick={() => setImages((prev) => prev.filter((_, i) => i !== idx))}
                      className="absolute right-1 top-1 rounded bg-white/90 p-1 text-red-600 shadow hover:bg-red-50"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* C. Medical / PDF Document Input */}
          <section aria-labelledby="doc-heading" className="surface-card rounded-2xl p-5 space-y-4">
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h2 id="doc-heading" className="text-sm font-bold text-slate-900">
                C. Medical History, Prescriptions &amp; Lab Reports (PDF/TXT)
              </h2>
            </div>

            <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border border-slate-300 bg-slate-50 px-4 py-4 text-xs font-semibold text-slate-800 hover:border-blue-400 hover:bg-blue-50/40">
              <Upload className="h-4 w-4 text-blue-700" aria-hidden="true" />
              Attach Medical PDFs / Prescriptions / Reports
              <input
                type="file"
                multiple
                accept=".pdf,.txt,application/pdf,text/plain"
                className="sr-only"
                onChange={(e) => handleDocumentFiles(e.target.files)}
              />
            </label>

            {documents.length > 0 && (
              <ul className="space-y-1.5">
                {documents.map((doc, idx) => (
                  <li
                    key={idx}
                    className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                  >
                    <span className="truncate text-slate-800">{doc.name}</span>
                    <button
                      type="button"
                      aria-label={`Remove document ${doc.name}`}
                      onClick={() => setDocuments((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-red-600 hover:text-red-800"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* D. Messy Text & Optional Location */}
          <section aria-labelledby="text-heading" className="surface-card rounded-2xl p-5 space-y-4">
            <div className="flex items-center gap-2">
              <MapPin className="h-4 w-4 text-blue-700" aria-hidden="true" />
              <h2 id="text-heading" className="text-sm font-bold text-slate-900">
                D. Unstructured Description &amp; Optional Location
              </h2>
            </div>

            <div>
              <label htmlFor="messy-text-area" className="block text-xs font-medium text-slate-700 mb-1">
                Natural Description (English, Bengali, Hindi, or mixed)
              </label>
              <textarea
                id="messy-text-area"
                rows={4}
                value={textInput}
                onChange={(e) => setTextInput(e.target.value)}
                placeholder="Describe what is happening in any language — e.g. symptoms, flooded road, landmark, urgent need..."
                className="w-full rounded-xl border border-slate-300 bg-white p-3 text-sm text-slate-900 placeholder-slate-400"
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="addr-input" className="block text-xs text-slate-600 mb-1">
                  Landmark / Address (optional)
                </label>
                <input
                  id="addr-input"
                  type="text"
                  value={address}
                  onChange={(e) => setAddress(e.target.value)}
                  placeholder="e.g. College Street, Kolkata"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
              </div>
              <div>
                <label htmlFor="city-input" className="block text-xs text-slate-600 mb-1">
                  City (optional)
                </label>
                <input
                  id="city-input"
                  type="text"
                  value={city}
                  onChange={(e) => setCity(e.target.value)}
                  placeholder="Kolkata / Bengaluru / Mumbai / Delhi"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900"
                />
              </div>
            </div>
          </section>
        </div>

        {/* Submit CTA + Processing Pipeline Progress Indicator */}
        <div className="surface-card rounded-2xl p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <p className="text-xs text-slate-600">
              All uploaded inputs are analyzed simultaneously. Missing details are flagged transparently—never fabricated.
            </p>
            <button
              type="submit"
              disabled={analyzing}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-700 px-6 py-3 text-sm font-bold tracking-wide text-white shadow-sm hover:bg-blue-800 disabled:opacity-60"
            >
              {analyzing ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : <Sparkles className="h-4 w-4" aria-hidden="true" />}
              {analyzing ? "ANALYSING INPUTS..." : "ANALYSE WITH GEMINI"}
            </button>
          </div>

          {(analyzing || result) && (
            <div aria-label="Visual processing progress indicator" className="grid gap-2 sm:grid-cols-3 lg:grid-cols-6">
              {PROCESSING_STEPS.map((label, idx) => {
                const done = result && !analyzing ? true : idx < activeStageIdx;
                const current = analyzing && idx === activeStageIdx;
                return (
                  <div
                    key={label}
                    className={`rounded-xl border px-3 py-2 text-[11px] flex items-center gap-1.5 ${
                      done
                        ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                        : current
                        ? "border-blue-300 bg-blue-50 text-blue-900"
                        : "border-slate-200 bg-slate-50 text-slate-500"
                    }`}
                  >
                    {done ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" aria-hidden="true" />
                    ) : current ? (
                      <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-blue-700" aria-hidden="true" />
                    ) : (
                      <span className="h-2 w-2 rounded-full bg-slate-300 shrink-0" />
                    )}
                    <span className="leading-tight font-medium">{label}</span>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </form>

      {/* Instant Structured Results */}
      {result && (
        <div className="space-y-6">
          <section aria-labelledby="analysis-result-heading" className="surface-card rounded-2xl p-6 space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-mono text-sm font-bold text-blue-700">{result.incident_id}</span>
                  <PriorityBadge priority={result.priority} />
                  <span className="rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                    {result.analysis_mode.startsWith("gemini") ? "Gemini Live Analysis" : "Demo Reasoning Mode"}
                  </span>
                  {result.is_simulated && <SimulatedPill label="SIMULATED DEMO" />}
                </div>
                <h2 id="analysis-result-heading" className="mt-1 text-xl font-bold text-slate-900">
                  {result.incident_type.replace(/_/g, " ").toUpperCase()} — {result.urgency_reason}
                </h2>
              </div>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
                <span className="text-[11px] font-bold uppercase tracking-wider text-blue-700">
                  Response in Reporter Language ({result.language_response.detected_language.toUpperCase()})
                </span>
                <p className="text-sm text-slate-900">{result.language_response.user_language_summary}</p>
              </div>
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-1.5">
                <span className="text-[11px] font-bold uppercase tracking-wider text-slate-700">
                  English Operator Briefing
                </span>
                <p className="text-sm text-slate-900">{result.language_response.english_briefing}</p>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {[
                { title: "User-Supplied Facts", items: result.source_attribution.user_supplied, color: "border-slate-200" },
                { title: "Extracted Intelligence", items: result.source_attribution.ai_extracted, color: "border-blue-200" },
                { title: "Externally Checked", items: result.source_attribution.externally_verified, color: "border-emerald-200" },
                { title: "Recommended Next Steps", items: result.source_attribution.ai_recommendations, color: "border-slate-300" },
              ].map((col) => (
                <div key={col.title} className={`rounded-xl border ${col.color} bg-slate-50/70 p-3 space-y-1.5`}>
                  <h3 className="text-xs font-bold text-slate-900">{col.title}</h3>
                  <ul className="space-y-1 text-xs text-slate-700 list-disc pl-4">
                    {(col.items.length ? col.items : ["None confirmed"]).map((it, i) => (
                      <li key={i}>{it}</li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>

            {result.clarification_questions.length > 0 && (
              <form
                onSubmit={submitClarifications}
                className="rounded-xl border border-amber-200 bg-amber-50 p-4 space-y-3"
              >
                <div className="flex items-center gap-2">
                  <AlertCircle className="h-4 w-4 text-amber-700" aria-hidden="true" />
                  <h3 className="text-sm font-bold text-amber-900">
                    Missing Information Detected — Answer to Refine Action Plan
                  </h3>
                </div>
                <div className="grid gap-3 md:grid-cols-2">
                  {result.clarification_questions.map((q, idx) => (
                    <div key={idx}>
                      <label htmlFor={`clarif-${idx}`} className="block text-xs font-medium text-amber-950 mb-1">
                        {q}
                      </label>
                      <input
                        id={`clarif-${idx}`}
                        type="text"
                        value={clarifications[q] || ""}
                        onChange={(e) => setClarifications((prev) => ({ ...prev, [q]: e.target.value }))}
                        placeholder="Enter clarification..."
                        className="w-full rounded-lg border border-amber-300 bg-white px-3 py-1.5 text-xs text-slate-900"
                      />
                    </div>
                  ))}
                </div>
                <button
                  type="submit"
                  disabled={updatingClarif}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-amber-600 px-3.5 py-1.5 text-xs font-bold text-white hover:bg-amber-700"
                >
                  <Send className="h-3.5 w-3.5" aria-hidden="true" />
                  {updatingClarif ? "Re-analysing..." : "Update Incident & Re-Analyse"}
                </button>
              </form>
            )}
          </section>

          <VerificationPanel evidence={result.evidence} overallStatus={result.verification_status} />

          <section aria-labelledby="generated-actions-heading" className="space-y-3">
            <h3 id="generated-actions-heading" className="text-lg font-bold text-slate-900">
              Recommended Actions (Human Approval Required)
            </h3>
            <ActionCardList
              actions={result.recommended_actions}
              incidentId={result.incident_id}
              onActionUpdated={(act) =>
                setResult((prev) =>
                  prev
                    ? {
                        ...prev,
                        recommended_actions: prev.recommended_actions.map((a) =>
                          a.id === act.id ? act : a
                        ),
                      }
                    : prev
                )
              }
            />
          </section>
        </div>
      )}
    </div>
  );
};
