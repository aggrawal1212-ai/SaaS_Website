import { authenticatedFetch } from "./auth";

export interface FileAsset {
  id: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  visibility: string;
  storage_path: string;
  url: string | null;
  created_at: string;
}

export function uploadDocument(file: File): Promise<FileAsset> {
  const formData = new FormData();
  formData.append("file", file);
  return authenticatedFetch<FileAsset>("/api/v1/documents/", {
    method: "POST",
    body: formData,
  });
}
