import { useEffect, useState } from "react";

/** Session-only preview. Never reads, submits or persists the file. */
export function useLocalFilePreview(file: File | null): string {
  const [preview, setPreview] = useState<{ file: File; url: string } | null>(null);
  useEffect(() => {
    if (!file || typeof URL.createObjectURL !== "function") {
      setPreview(null);
      return;
    }
    try {
      const url = URL.createObjectURL(file);
      setPreview({ file, url });
      return () => URL.revokeObjectURL(url);
    } catch {
      // A runtime may not support object URLs for this Blob implementation.
      // Keep file selection and analysis available without a preview.
      setPreview(null);
    }
  }, [file]);
  return preview?.file === file ? preview?.url ?? "" : "";
}

