"use client";

import Link from "next/link";
import { FormEvent, useEffect, useMemo, useState, type ReactNode } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../lib/auth";
import { uploadAdminDocument } from "../../../lib/document-admin";
import {
  createGalleryAlbum,
  createGalleryImage,
  deleteGalleryAlbum,
  deleteGalleryImage,
  fetchGalleryAlbums,
  fetchGalleryImages,
  slugify,
  updateGalleryAlbum,
  updateGalleryImage,
  type GalleryAlbum,
  type GalleryImage,
  type GalleryStatus,
} from "../../../lib/gallery-admin";
import { publicAssetUrl } from "../../../lib/public-site";
import { StatusBadge } from "../../../components/StatusBadge";
import { EditorAlert, EditorValidationSummary, FieldError, confirmEditorAction, looksLikeSlug, normalizeEditorError, type FieldIssue } from "../../../components/EditorFeedback";

interface AlbumFormState {
  id: string | null;
  title: string;
  slug: string;
  description: string;
  status: GalleryStatus;
}

const emptyAlbumForm: AlbumFormState = {
  id: null,
  title: "",
  slug: "",
  description: "",
  status: "draft",
};

export function GalleryManagementClient() {
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [albums, setAlbums] = useState<GalleryAlbum[]>([]);
  const [images, setImages] = useState<GalleryImage[]>([]);
  const [selectedAlbumId, setSelectedAlbumId] = useState<string>("");
  const [albumForm, setAlbumForm] = useState<AlbumFormState>(emptyAlbumForm);
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [caption, setCaption] = useState("");
  const [sequence, setSequence] = useState("0");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fieldIssues, setFieldIssues] = useState<FieldIssue[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingAlbum, setSavingAlbum] = useState(false);
  const [savingImage, setSavingImage] = useState(false);

  useEffect(() => {
    void loadData();
  }, []);

  async function loadData(nextSelectedAlbumId?: string) {
    setLoading(true);
    setError(null);
    try {
      const [user, albumList, imageList] = await Promise.all([fetchCurrentUser(), fetchGalleryAlbums(), fetchGalleryImages()]);
      setCurrentUser(user);
      setAlbums(albumList);
      setImages(imageList);
      const nextAlbumId = nextSelectedAlbumId || selectedAlbumId || albumList[0]?.id || "";
      setSelectedAlbumId(albumList.some((album) => album.id === nextAlbumId) ? nextAlbumId : albumList[0]?.id || "");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        window.location.href = "/auth/login";
        return;
      }
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  const tenantSlug = currentUser?.current_tenant?.slug ?? currentUser?.memberships[0]?.tenant.slug ?? "";

  const selectedAlbum = useMemo(
    () => albums.find((album) => album.id === selectedAlbumId) ?? null,
    [albums, selectedAlbumId],
  );

  const selectedImages = useMemo(
    () => images.filter((image) => image.album === selectedAlbumId).sort((a, b) => a.sequence - b.sequence),
    [images, selectedAlbumId],
  );

  function updateTitle(title: string) {
    setAlbumForm((current) => ({
      ...current,
      title,
      slug: current.id ? current.slug : slugify(title),
    }));
  }

  function editAlbum(album: GalleryAlbum) {
    setAlbumForm({
      id: album.id,
      title: album.title,
      slug: album.slug,
      description: album.description,
      status: album.status as GalleryStatus,
    });
    setSelectedAlbumId(album.id);
    setMessage(null);
    setError(null);
    setFieldIssues([]);
  }

  function resetAlbumForm() {
    setAlbumForm(emptyAlbumForm);
    setMessage(null);
    setError(null);
    setFieldIssues([]);
  }

  function fieldError(field: string): string | undefined {
    return fieldIssues.find((issue) => issue.field === field)?.message;
  }

  function setValidationFailure(issues: FieldIssue[]) {
    setFieldIssues(issues);
    setError("Fix the highlighted fields before saving.");
    setMessage(null);
  }

  function validateAlbumForm(): FieldIssue[] {
    const issues: FieldIssue[] = [];
    const slug = albumForm.slug.trim() || slugify(albumForm.title);
    if (!albumForm.title.trim()) issues.push({ field: "album.title", message: "Album title is required." });
    if (!slug) issues.push({ field: "album.slug", message: "Album slug is required." });
    else if (!looksLikeSlug(slug)) issues.push({ field: "album.slug", message: "Use a lowercase URL slug such as campus-events." });
    return issues;
  }

  function validateImageForm(): FieldIssue[] {
    const issues: FieldIssue[] = [];
    if (!selectedAlbumId) issues.push({ field: "image.album", message: "Create or select an album first." });
    if (!imageFile) issues.push({ field: "image.file", message: "Choose an image file before adding it." });
    else if (!imageFile.type.startsWith("image/")) issues.push({ field: "image.file", message: "Only image files can be added to the gallery." });
    if (Number.isNaN(Number(sequence || 0))) issues.push({ field: "image.sequence", message: "Sequence must be a number." });
    return issues;
  }

  async function handleAlbumSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const issues = validateAlbumForm();
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }
    if (albumForm.status === "published" && !confirmEditorAction("Publish this gallery album now?")) return;

    setSavingAlbum(true);
    setError(null);
    setMessage(null);
    setFieldIssues([]);
    try {
      const payload = {
        title: albumForm.title.trim(),
        slug: albumForm.slug.trim() || slugify(albumForm.title),
        description: albumForm.description,
        status: albumForm.status,
      };
      const saved = albumForm.id
        ? await updateGalleryAlbum(albumForm.id, payload)
        : await createGalleryAlbum(payload);
      setMessage(albumForm.id ? "Album updated." : "Album created.");
      setAlbumForm(emptyAlbumForm);
      await loadData(saved.id);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        window.location.href = "/auth/login";
        return;
      }
      setError(errorMessage(err));
    } finally {
      setSavingAlbum(false);
    }
  }

  async function handleDeleteAlbum(album: GalleryAlbum) {
    if (!confirmEditorAction(`Delete album "${album.title}"? Its gallery image rows will also be deleted.`)) return;
    setError(null);
    setMessage(null);
    try {
      await deleteGalleryAlbum(album.id);
      setMessage("Album deleted.");
      await loadData("");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function handleImageSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const issues = validateImageForm();
    if (issues.length) {
      setValidationFailure(issues);
      return;
    }
    const file = imageFile;
    if (!file) {
      setValidationFailure([{ field: "image.file", message: "Choose an image file before adding it." }]);
      return;
    }

    setSavingImage(true);
    setError(null);
    setMessage(null);
    setFieldIssues([]);
    try {
      const asset = await uploadAdminDocument(file, {
        visibility: selectedAlbum?.status === "published" ? "public" : "tenant_private",
        metadata: { category: "gallery", title: caption || file.name },
      });
      await createGalleryImage({
        album: selectedAlbumId,
        file_asset: asset.id,
        caption,
        sequence: Number(sequence || 0),
      });
      setImageFile(null);
      setCaption("");
      setSequence("0");
      setMessage("Image uploaded and attached to album.");
      await loadData(selectedAlbumId);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        window.location.href = "/auth/login";
        return;
      }
      setError(errorMessage(err));
    } finally {
      setSavingImage(false);
    }
  }

  async function publishAlbum(album: GalleryAlbum) {
    if (!confirmEditorAction(`Publish album "${album.title}" to the public gallery?`)) return;
    setError(null);
    setMessage(null);
    try {
      const updated = await updateGalleryAlbum(album.id, { status: "published" });
      setMessage("Album published. Attached files were made public where needed.");
      await loadData(updated.id);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function updateImageCaption(image: GalleryImage, nextCaption: string) {
    setError(null);
    try {
      await updateGalleryImage(image.id, { caption: nextCaption });
      await loadData(selectedAlbumId);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  async function removeImage(image: GalleryImage) {
    if (!confirmEditorAction("Remove this image from the gallery album? The media/file will remain in Media Library.")) return;
    setError(null);
    setMessage(null);
    try {
      await deleteGalleryImage(image.id);
      setMessage("Image removed from album.");
      await loadData(selectedAlbumId);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (loading) {
    return <Shell tenantSlug={tenantSlug}><p className="text-sm text-slate-600">Loading gallery manager...</p></Shell>;
  }

  return (
    <Shell tenantSlug={tenantSlug}>
      <EditorValidationSummary issues={fieldIssues} />
      {error ? <EditorAlert tone="error">{error}</EditorAlert> : null}
      {message ? <EditorAlert tone="success">{message}</EditorAlert> : null}

      <section className="grid gap-6 lg:grid-cols-[0.95fr_1.25fr]">
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-950">Albums</h2>
          <p className="mt-1 text-sm text-slate-600">Create draft albums first, attach images, then publish.</p>

          <form onSubmit={handleAlbumSubmit} className="mt-5 space-y-4">
            <label className="block text-sm font-medium text-slate-700">
              Title
              <input value={albumForm.title} onChange={(event) => updateTitle(event.target.value)} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" required />
              <FieldError message={fieldError("album.title")} />
            </label>
            <label className="block text-sm font-medium text-slate-700">
              Slug
              <input value={albumForm.slug} onChange={(event) => setAlbumForm((current) => ({ ...current, slug: event.target.value }))} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" required />
              <FieldError message={fieldError("album.slug")} />
            </label>
            <label className="block text-sm font-medium text-slate-700">
              Description
              <textarea value={albumForm.description} onChange={(event) => setAlbumForm((current) => ({ ...current, description: event.target.value }))} className="mt-1 min-h-24 w-full rounded-xl border border-slate-300 px-3 py-2" />
            </label>
            <label className="block text-sm font-medium text-slate-700">
              Status
              <select value={albumForm.status} onChange={(event) => setAlbumForm((current) => ({ ...current, status: event.target.value as GalleryStatus }))} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2">
                <option value="draft">Draft</option>
                <option value="published">Published</option>
                <option value="archived">Archived</option>
              </select>
            </label>
            <div className="flex flex-wrap gap-3">
              <button disabled={savingAlbum} className="rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
                {savingAlbum ? "Saving..." : albumForm.id ? "Update album" : "Create album"}
              </button>
              {albumForm.id ? <button type="button" onClick={resetAlbumForm} className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700">Cancel edit</button> : null}
            </div>
          </form>

          <div className="mt-6 space-y-3">
            {albums.map((album) => (
              <div key={album.id} className={`rounded-2xl border p-4 ${selectedAlbumId === album.id ? "border-blue-300 bg-blue-50" : "border-slate-200 bg-white"}`}>
                <button className="block w-full text-left" onClick={() => setSelectedAlbumId(album.id)}>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-medium text-slate-950">{album.title}</p>
                      <p className="mt-1 text-xs text-slate-500">/{album.slug} · {album.image_count} images</p>
                    </div>
                    <StatusBadge value={album.status} />
                  </div>
                </button>
                <div className="mt-3 flex flex-wrap gap-2">
                  <button onClick={() => editAlbum(album)} className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700">Edit</button>
                  {album.status !== "published" ? <button onClick={() => publishAlbum(album)} className="rounded-lg border border-blue-300 px-3 py-1 text-xs font-semibold text-blue-700">Publish</button> : null}
                  <button onClick={() => handleDeleteAlbum(album)} className="rounded-lg border border-red-200 px-3 py-1 text-xs font-semibold text-red-700">Delete</button>
                </div>
              </div>
            ))}
            {!albums.length ? <p className="rounded-2xl border border-dashed border-slate-300 p-4 text-sm text-slate-500">No albums yet.</p> : null}
          </div>
        </div>

        <div className="space-y-6">
          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
              <div>
                <h2 className="text-lg font-semibold text-slate-950">Images</h2>
                <p className="mt-1 text-sm text-slate-600">{selectedAlbum ? `Selected album: ${selectedAlbum.title}` : "Select or create an album."}</p>
              </div>
              {selectedAlbum ? <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" href={tenantSlug ? `/${tenantSlug}/gallery#${selectedAlbum.slug}` : "/dashboard/gallery"}>Public preview</Link> : null}
            </div>

            <form onSubmit={handleImageSubmit} className="mt-5 grid gap-4 rounded-2xl border border-slate-200 bg-slate-50 p-4 md:grid-cols-[1.2fr_1fr_0.4fr_auto] md:items-end">
              <label className="block text-sm font-medium text-slate-700">
                Image file
                <input type="file" accept="image/*" onChange={(event) => setImageFile(event.target.files?.[0] ?? null)} className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2" />
                <FieldError message={fieldError("image.file") || fieldError("image.album")} />
              </label>
              <label className="block text-sm font-medium text-slate-700">
                Caption
                <input value={caption} onChange={(event) => setCaption(event.target.value)} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" />
              </label>
              <label className="block text-sm font-medium text-slate-700">
                Seq.
                <input type="number" value={sequence} onChange={(event) => setSequence(event.target.value)} className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2" />
                <FieldError message={fieldError("image.sequence")} />
              </label>
              <button disabled={savingImage || !selectedAlbumId} className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
                {savingImage ? "Uploading..." : "Add image"}
              </button>
            </form>
          </div>

          <div className="grid gap-5 md:grid-cols-2">
            {selectedImages.map((image) => {
              const imageUrl = image.file_url || image.local_admin_url || "";
              return (
                <figure key={image.id} className="overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-sm">
                  {imageUrl ? (
                    <img src={publicAssetUrl(imageUrl)} alt={image.caption || image.file_name} className="h-56 w-full object-cover" />
                  ) : (
                    <div className="flex h-56 items-center justify-center bg-slate-100 text-sm text-slate-500">Image file is not publicly visible</div>
                  )}
                  <figcaption className="space-y-3 p-4">
                    <div className="flex items-center justify-between gap-3">
                      <p className="truncate text-sm font-medium text-slate-900">{image.file_name}</p>
                      <StatusBadge value={image.file_visibility} />
                    </div>
                    <input defaultValue={image.caption} onBlur={(event) => updateImageCaption(image, event.target.value)} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" placeholder="Caption" />
                    <div className="flex items-center justify-between gap-3 text-xs text-slate-500">
                      <span>Sequence: {image.sequence}</span>
                      <button onClick={() => removeImage(image)} className="font-semibold text-red-700">Remove</button>
                    </div>
                  </figcaption>
                </figure>
              );
            })}
            {selectedAlbumId && !selectedImages.length ? <p className="rounded-3xl border border-dashed border-slate-300 bg-white p-6 text-sm text-slate-500">No images in this album yet.</p> : null}
          </div>
        </div>
      </section>
    </Shell>
  );
}

function Shell({ children, tenantSlug }: { children: ReactNode; tenantSlug?: string }) {
  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="mb-6 flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <Link className="text-sm font-medium text-blue-700 hover:underline" href="/dashboard">← Back to dashboard</Link>
          <p className="mt-4 text-sm font-semibold uppercase tracking-wide text-blue-700">Public site</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">Gallery management</h1>
          <p className="mt-2 text-sm text-slate-600">Manage public albums and picture gallery images for the institution website.</p>
        </div>
        <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" href={tenantSlug ? `/${tenantSlug}/gallery` : "/dashboard/gallery"}>Public gallery</Link>
      </header>
      <div className="space-y-4">{children}</div>
    </main>
  );
}

function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return normalizeEditorError(err, "Unexpected error.");
}
