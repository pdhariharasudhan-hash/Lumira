import { useEffect, useState, type FormEvent } from "react";
import { api } from "../../api/client";
import { useLocalFilePreview } from "../Common/useLocalFilePreview";

const MAX_IMAGE_BYTES = 10_000_000;

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onerror = () => reject(new Error("The selected image could not be read."));
    reader.onload = () => {
      if (typeof reader.result !== "string") {
        reject(new Error("The selected image could not be encoded."));
        return;
      }
      const comma = reader.result.indexOf(",");
      if (comma < 0) {
        reject(new Error("The selected image could not be encoded."));
        return;
      }
      resolve(reader.result.slice(comma + 1));
    };
    reader.readAsDataURL(file);
  });
}

function asRecord(value: unknown): Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value)
    ? value as Record<string, unknown>
    : {};
}

export function ImageUnderstandingPanel() {
  const [file, setFile] = useState<File | null>(null);
  const [prompt, setPrompt] = useState("Describe this image and extract any readable text.");
  const [description, setDescription] = useState("");
  const [analyzedPrompt, setAnalyzedPrompt] = useState("");
  const validPreview = file && file.size <= MAX_IMAGE_BYTES && ["image/png", "image/jpeg", "image/webp"].includes(file.type) ? file : null;
  const preview = useLocalFilePreview(validPreview);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [savingReport, setSavingReport] = useState(false);
  const [savedImageArtifactId, setSavedImageArtifactId] = useState("");
  const [savedReportArtifactId, setSavedReportArtifactId] = useState("");
  const [savedReport, setSavedReport] = useState("");
  const [visionProviderState, setVisionProviderState] = useState<Record<string, unknown> | null>(null);
  const [providerStatusLoading, setProviderStatusLoading] = useState(true);
  const [providerStatusError, setProviderStatusError] = useState("");
  const [providerStatusRefresh, setProviderStatusRefresh] = useState(0);

  useEffect(() => {
    let current = true;
    setProviderStatusLoading(true);
    setProviderStatusError("");
    api.providerStatus()
      .then((result) => {
        if (current) setVisionProviderState(asRecord(asRecord(result.providers).image_understanding));
      })
      .catch((cause: unknown) => {
        if (!current) return;
        setVisionProviderState(null);
        setProviderStatusError(cause instanceof Error ? cause.message : "Provider status could not be loaded.");
      })
      .finally(() => {
        if (current) setProviderStatusLoading(false);
      });
    return () => { current = false; };
  }, [providerStatusRefresh]);

  const providerRegistered = visionProviderState?.registered === true;
  const providerConfigured = visionProviderState?.configured === true;
  const providerImplementation = typeof visionProviderState?.implementation === "string"
    ? visionProviderState.implementation
    : "Configured provider";
  const providerExecutionMode = visionProviderState?.execution_mode === "local" ? "local" : "remote/external";

  function selectImage(next: File | null) {
    if (loading || savingReport) return;
    setFile(next);
    setDescription("");
    setAnalyzedPrompt("");
    setError("");
    setSavedImageArtifactId("");
    setSavedReportArtifactId("");
    setSavedReport("");
  }

  async function saveAnalysis() {
    if (!description.trim() || !file || savingReport) return;
    setSavingReport(true);
    setError("");
    let imageWasSaved = Boolean(savedImageArtifactId);
    try {
      let imageArtifactId = savedImageArtifactId;
      if (!imageArtifactId) {
        const imageExtension = file.type === "image/jpeg" ? "jpg" : file.type === "image/webp" ? "webp" : "png";
        const imageBase64 = await fileToBase64(file);
        const imageResult = await api.createBinaryArtifact({
          type: "images",
          content_base64: imageBase64,
          source: `image_analysis_source:${file.name}`,
          extension: imageExtension,
        });
        const imageRecord = typeof imageResult.artifact === "object" && imageResult.artifact !== null
          ? imageResult.artifact as Record<string, unknown>
          : {};
        imageArtifactId = typeof imageRecord.artifact_id === "string"
          ? imageRecord.artifact_id
          : typeof imageResult.artifact_id === "string" ? imageResult.artifact_id : "";
        if (imageResult.success !== true) {
          throw new Error("The original image could not be saved to Artifact Manager.");
        }
        imageWasSaved = true;
        setSavedImageArtifactId(imageArtifactId || "saved");
      }

      if (!savedReportArtifactId) {
        const title = `Image analysis — ${file.name}`;
        const imageReference = imageArtifactId && imageArtifactId !== "saved"
          ? imageArtifactId
          : "Saved to Artifact Manager";
        const content = `# ${title}\n\n**Original image artifact:** ${imageReference}\n\n**Image:** ${file.name}\n\n**Inspection request:**\n${analyzedPrompt}\n\n**Lumira analysis:**\n${description.trim()}\n`;
        const result = await api.createArtifact({
          type: "reports",
          content,
          source: `image_analysis:${file.name}`,
          extension: "md",
        });
        const reportRecord = typeof result.artifact === "object" && result.artifact !== null
          ? result.artifact as Record<string, unknown>
          : {};
        const reportArtifactId = typeof reportRecord.artifact_id === "string"
          ? reportRecord.artifact_id
          : typeof result.artifact_id === "string" ? result.artifact_id : "";
        if (result.success !== true) {
          throw new Error("The analysis report could not be saved to Artifact Manager.");
        }
        setSavedReportArtifactId(reportArtifactId || "saved");
        setSavedReport(
          imageArtifactId && imageArtifactId !== "saved" && reportArtifactId
            ? `Saved original image (${imageArtifactId}) and analysis report (${reportArtifactId}) to Artifact Manager.`
            : "Saved the original image and analysis report to Artifact Manager.",
        );
      } else {
        setSavedReport("The image and analysis report are saved to Artifact Manager.");
      }
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "The analysis could not be saved.";
      setError(imageWasSaved
        ? `The original image is saved. ${message} Retry to save the report without duplicating the image.`
        : message);
    } finally {
      setSavingReport(false);
    }
  }
  async function analyze(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setDescription("");
    setSavedReport("");
    setSavedReportArtifactId("");
    if (!file) {
      setError("Choose a PNG, JPEG, or WebP image first.");
      return;
    }
    if (file.size > MAX_IMAGE_BYTES) {
      setError("The image must be 10 MB or smaller.");
      return;
    }
    if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
      setError("Only PNG, JPEG, and WebP images are supported.");
      return;
    }
    if (!prompt.trim()) {
      setError("Enter what Lumira should inspect in the image.");
      return;
    }
    setLoading(true);
    try {
      const image_base64 = await fileToBase64(file);
      const result = await api.analyzeImage(image_base64, prompt.trim());
      if (result.success === false || typeof result.description !== "string" || !result.description.trim()) {
        throw new Error("The vision provider did not return an analysis.");
      }
      setAnalyzedPrompt(prompt.trim());
      setDescription(result.description);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Image analysis failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="image-analysis-page">
      <header className="workspace-page-heading">
        <div>
          <span className="eyebrow">MULTIMODAL</span>
          <h2>Image Analysis</h2>
          <p>Ask Lumira to describe an image, inspect a circuit, or extract readable text. A configured vision provider is required.</p>
        </div>
      </header>
      <div className="image-analysis-message" aria-live="polite">
        <div className="entity-actions">
          <strong>Vision provider</strong>
          <span className="status-pill">
            {providerStatusLoading ? "Checking…" : providerStatusError ? "Unknown" : providerRegistered ? "Registered" : providerConfigured ? "Configured, not registered" : "Not configured"}
          </span>
          <button className="secondary-action" type="button" disabled={providerStatusLoading} onClick={() => setProviderStatusRefresh((value) => value + 1)}>
            {providerStatusLoading ? "Refreshing…" : "Refresh status"}
          </button>
        </div>
        {providerStatusError
          ? <p role="alert">Could not load provider status: {providerStatusError}</p>
          : providerRegistered
            ? <p>{providerImplementation} · {providerExecutionMode}. Registration confirms configuration only; it does not prove the model is installed or reachable. An analysis request verifies actual availability.</p>
            : providerConfigured
              ? <p>A vision provider is enabled in configuration but was not registered. Check the relevant API key or local provider setup, then refresh.</p>
              : <p>No vision provider is registered. Configure either the remote vision provider with its API key or enable local Ollama vision.</p>}
      </div>
      <form className="image-analysis-form" onSubmit={(event) => void analyze(event)}
        onDragOver={(event) => { if (event.dataTransfer.types.includes("Files")) event.preventDefault(); }}
        onDrop={(event) => {
          if (!event.dataTransfer.files.length) return;
          event.preventDefault();
          if (event.dataTransfer.files.length !== 1) { setError("Select one image at a time."); return; }
          selectImage(event.dataTransfer.files[0]);
        }}
        onPaste={(event) => {
          const images = Array.from(event.clipboardData.files).filter((item) => item.type.startsWith("image/"));
          if (!images.length) return;
          event.preventDefault();
          if (images.length !== 1) { setError("Select one image at a time."); return; }
          selectImage(images[0]);
        }}>
        <p>Choose, drop or paste one image. Preview stays on this device; analysis sends the image to the configured provider only when requested.</p>
        <label>
          Image file
          <input type="file" accept="image/png,image/jpeg,image/webp" disabled={loading || savingReport} onChange={(event) => {
            selectImage(event.target.files?.[0] ?? null);
            event.target.value = "";
          }} />
        </label>
        {preview && <img src={preview} alt="Selected image preview" style={{ maxWidth: "100%", maxHeight: 260, objectFit: "contain", borderRadius: 10 }} />}
        {file && <div className="entity-actions"><p className="image-analysis-file">{file.name} · {(file.size / (1024 * 1024)).toFixed(2)} MB</p><button className="secondary-action" type="button" disabled={loading || savingReport} onClick={() => selectImage(null)}>Remove image</button></div>}
        <label>
          What should Lumira inspect?
          <textarea rows={4} maxLength={4000} disabled={loading || savingReport} value={prompt} onChange={(event) => setPrompt(event.target.value)} />
        </label>
        <button className="primary-action" type="submit" disabled={loading || savingReport || !file}>
          {loading ? "Analyzing…" : "Analyze image"}
        </button>
      </form>
      {error && <div className="image-analysis-message is-error" role="alert">{error}</div>}
      {description && <section className="image-analysis-result" aria-live="polite"><h3>Analysis</h3><p><strong>Request:</strong> {analyzedPrompt}</p><p>{description}</p><button className="primary-action" type="button" disabled={savingReport || Boolean(savedReport)} onClick={() => void saveAnalysis()}>{savingReport ? "Saving image and report…" : savedReport ? "Saved to Artifact Manager" : "Save image + analysis to Artifact Manager"}</button>{savedReport && <p role="status">{savedReport}</p>}</section>}
    </section>
  );
}
