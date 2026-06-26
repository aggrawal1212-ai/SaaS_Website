import { authenticatedFetch } from "./auth";
import { listResults, type PaginatedResponse, type QueryParams } from "./api-client";

export type GalleryStatus = "draft" | "published" | "archived";

export interface GalleryImage {
  id: string;
  album: string;
  album_title: string;
  file_asset: string;
  file_name: string;
  file_mime_type: string;
  file_visibility: string;
  file_url: string | null;
  local_admin_url: string | null;
  caption: string;
  sequence: number;
  created_at: string;
  updated_at: string;
}

export interface GalleryAlbum {
  id: string;
  title: string;
  slug: string;
  description: string;
  status: GalleryStatus | string;
  image_count: number;
  images: GalleryImage[];
  created_at: string;
  updated_at: string;
}

export interface GalleryAlbumPayload {
  title: string;
  slug: string;
  description?: string;
  status: GalleryStatus;
}

export interface GalleryImagePayload {
  album: string;
  file_asset: string;
  caption?: string;
  sequence?: number;
}

async function fetchAdminList<T>(path: string, query?: QueryParams): Promise<T[]> {
  const payload = await authenticatedFetch<T[] | PaginatedResponse<T>>(path, { query });
  return listResults(payload);
}

export function fetchGalleryAlbums(): Promise<GalleryAlbum[]> {
  return fetchAdminList<GalleryAlbum>("/api/v1/gallery/albums/");
}

export function createGalleryAlbum(payload: GalleryAlbumPayload): Promise<GalleryAlbum> {
  return authenticatedFetch<GalleryAlbum>("/api/v1/gallery/albums/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateGalleryAlbum(albumId: string, payload: Partial<GalleryAlbumPayload>): Promise<GalleryAlbum> {
  return authenticatedFetch<GalleryAlbum>(`/api/v1/gallery/albums/${albumId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteGalleryAlbum(albumId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/gallery/albums/${albumId}/`, { method: "DELETE" });
}

export function fetchGalleryImages(albumId?: string): Promise<GalleryImage[]> {
  return fetchAdminList<GalleryImage>("/api/v1/gallery/images/", albumId ? { album: albumId } : undefined);
}

export function createGalleryImage(payload: GalleryImagePayload): Promise<GalleryImage> {
  return authenticatedFetch<GalleryImage>("/api/v1/gallery/images/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateGalleryImage(imageId: string, payload: Partial<GalleryImagePayload>): Promise<GalleryImage> {
  return authenticatedFetch<GalleryImage>(`/api/v1/gallery/images/${imageId}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteGalleryImage(imageId: string): Promise<void> {
  return authenticatedFetch<void>(`/api/v1/gallery/images/${imageId}/`, { method: "DELETE" });
}

export function slugify(value: string): string {
  return value
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120);
}
