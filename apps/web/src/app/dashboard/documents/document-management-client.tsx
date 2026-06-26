"use client";

import Link from "next/link";
import { type ChangeEvent, type FormEvent, useEffect, useMemo, useState } from "react";
import { ApiError } from "../../../lib/api-client";
import { fetchCurrentUser, type CurrentUser } from "../../../lib/auth";
import { hasPermission } from "../../../lib/permissions";
import {
  applyStorageLifecyclePolicy,
  archiveDocument,
  bulkDocumentAction,
  completeDirectUploadSession,
  deleteDocument,
  documentLifecycleEventsCsvUrl,
  documentMetadataCsvUrl,
  documentMetadataTemplateCsvUrl,
  fetchDocumentReviewReminderPreview,
  fetchMediaBillingEvents,
  fetchCDNInvalidations,
  enqueueDocumentDerivativeJob,
  fetchDirectUploadSessions,
  fetchDirectUploadProviderEventLogs,
  fetchDocumentLifecycleEvents,
  fetchDocumentMaintenance,
  fetchDocumentManagerOptions,
  fetchDocumentUsage,
  fetchDocuments,
  fetchMediaAnalytics,
  fetchMediaAuditReport,
  fetchMediaAuditReportDeliveries,
  fetchMediaGovernanceSLA,
  fetchMediaJobs,
  fetchMediaProviderChecklist,
  fetchP7MediaCloseout,
  fetchMediaStorageHealth,
  fetchStorageLifecyclePolicy,
  fetchRestrictedAccessRequests,
  formatBytes,
  generateDocumentDerivatives,
  mediaAnalyticsCsvUrl,
  mediaAuditReportCsvUrl,
  mediaGovernanceSlaCsvUrl,
  p7MediaCloseoutCsvUrl,
  mediaBillingEventsCsvUrl,
  processCDNInvalidations,
  queueCDNInvalidation,
  getDocumentDownloadUrl,
  importDocumentMetadataCsv,
  prepareDirectUploadSession,
  queueDocumentDerivatives,
  replaceDocumentFile,
  replayDirectUploadProviderEvent,
  retryMediaJob,
  runDocumentReviewReminders,
  runMediaAuditReportDelivery,
  runMediaBillingAction,
  runMediaJobNow,
  updateDocument,
  uploadAdminDocument,
  type AdminFileAsset,
  type DocumentCategoryOption,
  type DocumentOwnerOption,
  type DirectUploadSessionPayload,
  type DirectUploadProviderEventLogPayload,
  type DocumentLifecycleEvent,
  type DocumentMaintenancePayload,
  type CDNInvalidationPayload,
  type DocumentVisibility,
  type MediaAnalyticsPayload,
  type MediaAuditReportPayload,
  type MediaAuditReportDeliveryPayload,
  type MediaGovernanceSLAPayload,
  type MediaJobPayload,
  type MediaBillingEventPayload,
  type DocumentReviewReminderPayload,
  type MediaProviderChecklistPayload,
  type P7MediaCloseoutPayload,
  type MediaStorageHealthPayload,
  type StorageLifecyclePolicyPayload,
  type RestrictedAccessGrantPayload,
} from "../../../lib/document-admin";
import { StatusBadge } from "../../../components/StatusBadge";
import { EditorAlert, confirmEditorAction, normalizeEditorError } from "../../../components/EditorFeedback";

type Message = { type: "success" | "error"; text: string } | null;
type DocumentLifecycleFormStatus = "active" | "review_due" | "expired" | "archived";

const VISIBILITY_OPTIONS: Array<{ value: DocumentVisibility | ""; label: string }> = [
  { value: "", label: "All visibility" },
  { value: "tenant_private", label: "Institution private" },
  { value: "public", label: "Public" },
  { value: "restricted", label: "Restricted" },
];

export function DocumentManagementClient() {
  const [currentUser, setCurrentUser] = useState<CurrentUser | null>(null);
  const [documents, setDocuments] = useState<AdminFileAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<Message>(null);
  const [query, setQuery] = useState("");
  const [visibilityFilter, setVisibilityFilter] = useState<DocumentVisibility | "">("");
  const [categories, setCategories] = useState<DocumentCategoryOption[]>([]);
  const [ownerOptions, setOwnerOptions] = useState<DocumentOwnerOption[]>([]);
  const [maintenance, setMaintenance] = useState<DocumentMaintenancePayload | null>(null);
  const [storageHealth, setStorageHealth] = useState<MediaStorageHealthPayload | null>(null);
  const [mediaJobs, setMediaJobs] = useState<MediaJobPayload[]>([]);
  const [directUploadSessions, setDirectUploadSessions] = useState<DirectUploadSessionPayload[]>([]);
  const [providerEventLogs, setProviderEventLogs] = useState<DirectUploadProviderEventLogPayload[]>([]);
  const [lifecycleEvents, setLifecycleEvents] = useState<DocumentLifecycleEvent[]>([]);
  const [mediaAnalytics, setMediaAnalytics] = useState<MediaAnalyticsPayload | null>(null);
  const [mediaAuditReport, setMediaAuditReport] = useState<MediaAuditReportPayload | null>(null);
  const [mediaAuditDeliveries, setMediaAuditDeliveries] = useState<MediaAuditReportDeliveryPayload[]>([]);
  const [mediaGovernanceSLA, setMediaGovernanceSLA] = useState<MediaGovernanceSLAPayload | null>(null);
  const [cdnInvalidations, setCdnInvalidations] = useState<CDNInvalidationPayload[]>([]);
  const [restrictedAccessRequests, setRestrictedAccessRequests] = useState<RestrictedAccessGrantPayload[]>([]);
  const [storageLifecyclePolicy, setStorageLifecyclePolicy] = useState<StorageLifecyclePolicyPayload | null>(null);
  const [mediaBillingEvents, setMediaBillingEvents] = useState<MediaBillingEventPayload[]>([]);
  const [reviewReminderPreview, setReviewReminderPreview] = useState<DocumentReviewReminderPayload | null>(null);
  const [providerChecklist, setProviderChecklist] = useState<MediaProviderChecklistPayload | null>(null);
  const [p7Closeout, setP7Closeout] = useState<P7MediaCloseoutPayload | null>(null);
  const [metadataCsvFile, setMetadataCsvFile] = useState<File | null>(null);

  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadVisibility, setUploadVisibility] = useState<DocumentVisibility>("tenant_private");
  const [metadataTitle, setMetadataTitle] = useState("");
  const [metadataCategory, setMetadataCategory] = useState("");
  const [metadataNotes, setMetadataNotes] = useState("");
  const [metadataTags, setMetadataTags] = useState("");

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editVisibility, setEditVisibility] = useState<DocumentVisibility>("tenant_private");
  const [editTitle, setEditTitle] = useState("");
  const [editCategory, setEditCategory] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [editTags, setEditTags] = useState("");
  const [editOwner, setEditOwner] = useState("");
  const [editReviewDueAt, setEditReviewDueAt] = useState("");
  const [editExpiresAt, setEditExpiresAt] = useState("");
  const [editLifecycleStatus, setEditLifecycleStatus] = useState<DocumentLifecycleFormStatus>("active");

  const [replacingId, setReplacingId] = useState<string | null>(null);
  const [replacementFile, setReplacementFile] = useState<File | null>(null);
  const [replacementReason, setReplacementReason] = useState("");

  const tenant = currentUser?.current_tenant ?? currentUser?.memberships[0]?.tenant ?? null;
  const canUpload = hasPermission(currentUser, "documents.upload");
  const canPublish = hasPermission(currentUser, "documents.publish");
  const canArchive = hasPermission(currentUser, "documents.archive");
  const canViewRestricted = hasPermission(currentUser, "documents.view_restricted");

  useEffect(() => {
    let mounted = true;
    async function load() {
      setLoading(true);
      setMessage(null);
      try {
        const [user, rows, options, maintenancePayload, jobPayload, storagePayload, directPayload, providerEventPayload, eventPayload, analyticsPayload, auditReportPayload, auditDeliveryPayload, governanceSlaPayload, closeoutPayload, cdnPayload, accessPayload, lifecyclePolicyPayload, billingPayload, reminderPayload, checklistPayload] = await Promise.all([
          fetchCurrentUser(),
          fetchDocuments({ q: query, visibility: visibilityFilter, limit: 250 }),
          fetchDocumentManagerOptions(),
          fetchDocumentMaintenance(),
          fetchMediaJobs({ limit: 20 }),
          fetchMediaStorageHealth(),
          fetchDirectUploadSessions({ limit: 10 }),
          fetchDirectUploadProviderEventLogs({ limit: 10 }),
          fetchDocumentLifecycleEvents({ limit: 10 }),
          fetchMediaAnalytics(30),
          fetchMediaAuditReport(30),
          fetchMediaAuditReportDeliveries({ limit: 10 }),
          fetchMediaGovernanceSLA(30),
          fetchP7MediaCloseout(30),
          fetchCDNInvalidations({ limit: 10 }),
          fetchRestrictedAccessRequests({ limit: 10 }),
          fetchStorageLifecyclePolicy(),
          fetchMediaBillingEvents({ limit: 10 }),
          fetchDocumentReviewReminderPreview(14),
          fetchMediaProviderChecklist(),
        ]);
        if (!mounted) return;
        setCurrentUser(user);
        setDocuments(rows);
        setCategories(options.categories);
        setOwnerOptions(options.owner_options);
        setMaintenance(maintenancePayload);
        setStorageHealth(storagePayload);
        setMediaJobs(jobPayload.results);
        setDirectUploadSessions(directPayload.results);
        setProviderEventLogs(providerEventPayload.results);
        setLifecycleEvents(eventPayload.results);
        setMediaAnalytics(analyticsPayload);
        setMediaAuditReport(auditReportPayload);
        setMediaAuditDeliveries(auditDeliveryPayload.results);
        setMediaGovernanceSLA(governanceSlaPayload);
        setP7Closeout(closeoutPayload);
        setCdnInvalidations(cdnPayload.results);
        setRestrictedAccessRequests(accessPayload.results);
        setStorageLifecyclePolicy(lifecyclePolicyPayload);
        setMediaBillingEvents(billingPayload.results);
        setReviewReminderPreview(reminderPayload);
        setProviderChecklist(checklistPayload);
      } catch (error) {
        if (!mounted) return;
        if (error instanceof ApiError && error.status === 401) {
          window.location.href = "/auth/login";
          return;
        }
        setMessage({ type: "error", text: errorMessage(error) });
      } finally {
        if (mounted) setLoading(false);
      }
    }
    load();
    return () => {
      mounted = false;
    };
  }, [query, visibilityFilter]);

  const sortedDocuments = useMemo(
    () => [...documents].sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()),
    [documents],
  );

  const stats = useMemo(() => {
    const totalSize = documents.reduce((sum, item) => sum + item.size_bytes, 0);
    return {
      total: documents.length,
      publicCount: documents.filter((item) => item.visibility === "public").length,
      privateCount: documents.filter((item) => item.visibility === "tenant_private").length,
      totalSize,
      publicDownloads: documents.reduce((sum, item) => sum + (item.public_download_count || 0), 0),
      imagesNeedingDerivatives: documents.filter((item) => {
        const status = item.governance?.derivative_status;
        return Boolean(status && (status.queued_count || status.planned_count || status.failed_count || status.missing_generated_count));
      }).length,
    };
  }, [documents]);

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    setUploadFile(event.target.files?.[0] ?? null);
  }

  async function handleUpload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!uploadFile) {
      setMessage({ type: "error", text: "Select a file before uploading." });
      return;
    }
    if (!canUpload) {
      setMessage({ type: "error", text: "You do not have permission to upload documents." });
      return;
    }
    if (uploadVisibility === "public" && !canPublish) {
      setMessage({ type: "error", text: "You do not have permission to upload public documents." });
      return;
    }
    if (metadataTitle.length > 120) {
      setMessage({ type: "error", text: "Document title should stay within 120 characters." });
      return;
    }
    if (metadataNotes.length > 1000) {
      setMessage({ type: "error", text: "Document notes should stay within 1000 characters." });
      return;
    }
    if (uploadVisibility === "public" && !confirmEditorAction("Upload this document as public?")) return;

    setSaving(true);
    setMessage(null);
    try {
      const saved = await uploadAdminDocument(uploadFile, {
        visibility: uploadVisibility,
        category: metadataCategory || undefined,
        metadata: buildMetadata(metadataTitle, metadataNotes, metadataTags),
      });
      setDocuments((current) => [saved, ...current.filter((item) => item.id !== saved.id)]);
      setUploadFile(null);
      setMetadataTitle("");
      setMetadataNotes("");
      setMetadataTags("");
      const input = document.getElementById("document-file-input") as HTMLInputElement | null;
      if (input) input.value = "";
      setMessage({ type: "success", text: "Document uploaded successfully." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function prepareSelectedDirectUpload() {
    if (!uploadFile) {
      setMessage({ type: "error", text: "Select a file before preparing a direct upload." });
      return;
    }
    if (!canUpload) {
      setMessage({ type: "error", text: "You do not have permission to upload documents." });
      return;
    }
    if (uploadVisibility === "public" && !canPublish) {
      setMessage({ type: "error", text: "You do not have permission to prepare public document uploads." });
      return;
    }
    if (metadataTitle.length > 120) {
      setMessage({ type: "error", text: "Document title should stay within 120 characters." });
      return;
    }
    if (uploadVisibility === "public" && !confirmEditorAction("Prepare this direct upload as public?")) return;
    setSaving(true);
    setMessage(null);
    try {
      const session = await prepareDirectUploadSession({
        original_filename: uploadFile.name,
        mime_type: uploadFile.type || "application/octet-stream",
        size_bytes: uploadFile.size,
        visibility: uploadVisibility,
        category: metadataCategory || undefined,
        metadata: buildMetadata(metadataTitle, metadataNotes, metadataTags),
      });
      setDirectUploadSessions((current) => [session, ...current.filter((item) => item.id !== session.id)].slice(0, 10));
      setMessage({
        type: session.status === "prepared" ? "success" : "error",
        text: session.status === "prepared"
          ? "Direct-upload session prepared. Upload the file to the provider URL, then complete the session."
          : `Direct upload is not ready: ${session.error_message || session.status}.`,
      });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function completeDirectUpload(session: DirectUploadSessionPayload) {
    setSaving(true);
    setMessage(null);
    try {
      const payload = await completeDirectUploadSession(session.id);
      setDirectUploadSessions((current) => [payload.session, ...current.filter((item) => item.id !== payload.session.id)].slice(0, 10));
      setDocuments((current) => upsertById(current, payload.asset));
      setMessage({ type: "success", text: "Direct-upload metadata completed and document added to the library." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  function startEdit(asset: AdminFileAsset) {
    setEditingId(asset.id);
    setEditVisibility(normalizeVisibility(asset.visibility));
    setEditTitle(readMetadataString(asset.metadata, "title"));
    setEditCategory(asset.category || "");
    setEditNotes(readMetadataString(asset.metadata, "notes"));
    setEditTags(readTags(asset.metadata));
    setEditOwner(asset.document_owner || "");
    setEditReviewDueAt(asset.review_due_at || "");
    setEditExpiresAt(asset.expires_at || "");
    setEditLifecycleStatus(normalizeLifecycleStatus(asset.lifecycle_status));
    setMessage(null);
  }

  function cancelEdit() {
    setEditingId(null);
    setEditVisibility("tenant_private");
    setEditTitle("");
    setEditCategory("");
    setEditNotes("");
    setEditTags("");
    setEditOwner("");
    setEditReviewDueAt("");
    setEditExpiresAt("");
    setEditLifecycleStatus("active");
  }

  function startReplacement(asset: AdminFileAsset) {
    setReplacingId(asset.id);
    setReplacementFile(null);
    setReplacementReason("");
    setMessage(null);
  }

  function cancelReplacement() {
    setReplacingId(null);
    setReplacementFile(null);
    setReplacementReason("");
  }

  async function saveReplacement(asset: AdminFileAsset) {
    if (!replacementFile) {
      setMessage({ type: "error", text: "Select the replacement file." });
      return;
    }
    if (asset.visibility === "public" && !canPublish) {
      setMessage({ type: "error", text: "You do not have permission to replace a public document." });
      return;
    }
    if (replacementReason.length > 250) {
      setMessage({ type: "error", text: "Replacement reason should stay within 250 characters." });
      return;
    }
    if (!confirmEditorAction(`Replace the file for ${asset.original_filename}?`)) return;
    setSaving(true);
    setMessage(null);
    try {
      const saved = await replaceDocumentFile(asset.id, replacementFile, {
        preserve_public_url: true,
        change_reason: replacementReason,
      });
      setDocuments((current) => upsertById(current, saved));
      cancelReplacement();
      setMessage({ type: "success", text: "Document file replaced and previous version recorded." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function openAuthorisedDownload(asset: AdminFileAsset) {
    try {
      const payload = await getDocumentDownloadUrl(asset.id);
      if (!payload.url) {
        setMessage({ type: "error", text: `Download URL is not ready yet (${payload.provider_status || "pending"}).` });
        return;
      }
      window.open(payload.url, "_blank", "noopener,noreferrer");
      if (payload.provider_status || payload.cache_control) {
        setMessage({ type: "success", text: `Download URL ready (${payload.provider_status || "ready"}${payload.cdn_enabled ? ", CDN" : ""}).` });
      }
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    }
  }

  async function saveEdit(asset: AdminFileAsset) {
    if (editVisibility === "public" && !canPublish) {
      setMessage({ type: "error", text: "You do not have permission to make documents public." });
      return;
    }
    if (editTitle.length > 120) {
      setMessage({ type: "error", text: "Document title should stay within 120 characters." });
      return;
    }
    if (editNotes.length > 1000) {
      setMessage({ type: "error", text: "Document notes should stay within 1000 characters." });
      return;
    }
    if (editVisibility === "public" && asset.visibility !== "public" && !confirmEditorAction(`Make ${asset.original_filename} public?`)) return;
    setSaving(true);
    setMessage(null);
    try {
      const saved = await updateDocument(asset.id, {
        visibility: editVisibility,
        category: editCategory || null,
        metadata: buildMetadata(editTitle, editNotes, editTags),
        document_owner: editOwner || null,
        review_due_at: editReviewDueAt || null,
        expires_at: editExpiresAt || null,
        lifecycle_status: editLifecycleStatus,
      });
      setDocuments((current) => upsertById(current, saved));
      cancelEdit();
      setMessage({ type: "success", text: "Document metadata updated." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function removeDocument(asset: AdminFileAsset) {
    if (!canArchive) {
      setMessage({ type: "error", text: "You do not have permission to delete or archive documents." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const usage = await fetchDocumentUsage(asset.id);
      if (!usage.can_delete) {
        setMessage({ type: "error", text: usageWarningText(usage.usage) });
        return;
      }
      const confirmed = confirmEditorAction(`Delete ${asset.original_filename}? This removes the file permanently because no active usage was found.`);
      if (!confirmed) return;
      await deleteDocument(asset.id);
      setDocuments((current) => current.filter((item) => item.id !== asset.id));
      setMessage({ type: "success", text: "Document deleted." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function archiveSelectedDocument(asset: AdminFileAsset) {
    if (!canArchive) {
      setMessage({ type: "error", text: "You do not have permission to archive documents." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const usage = await fetchDocumentUsage(asset.id);
      if (!usage.can_archive) {
        setMessage({ type: "error", text: usageWarningText(usage.usage) });
        return;
      }
      if (!confirmEditorAction(`Archive ${asset.original_filename}?`)) return;
      const saved = await archiveDocument(asset.id);
      setDocuments((current) => upsertById(current, saved));
      setMessage({ type: "success", text: "Document archived." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function queueDerivatives(asset: AdminFileAsset) {
    setSaving(true);
    setMessage(null);
    try {
      const payload = await queueDocumentDerivatives(asset.id);
      setDocuments((current) => upsertById(current, payload.asset));
      setMessage({ type: payload.result.queued ? "success" : "error", text: payload.result.queued ? `Queued ${payload.result.variant_count} responsive image variant(s).` : `No derivatives queued: ${payload.result.reason || "not required"}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function generateDerivatives(asset: AdminFileAsset) {
    setSaving(true);
    setMessage(null);
    try {
      const payload = await generateDocumentDerivatives(asset.id);
      setDocuments((current) => upsertById(current, payload.asset));
      setMessage({
        type: payload.result.generated ? "success" : "error",
        text: payload.result.generated
          ? `Generated ${payload.result.generated_count} responsive image variant(s).`
          : `Derivative generation not completed: ${payload.result.reason || payload.result.status || "not ready"}.`,
      });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function enqueueDerivativeJob(asset: AdminFileAsset) {
    setSaving(true);
    setMessage(null);
    try {
      const payload = await enqueueDocumentDerivativeJob(asset.id);
      setMediaJobs((current) => [payload.job, ...current.filter((job) => job.id !== payload.job.id)].slice(0, 20));
      setMessage({ type: "success", text: `Media job queued for ${asset.original_filename}. You can process it from the jobs panel.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function retryJob(job: MediaJobPayload) {
    setSaving(true);
    setMessage(null);
    try {
      const saved = await retryMediaJob(job.id);
      setMediaJobs((current) => [saved, ...current.filter((item) => item.id !== saved.id)].slice(0, 20));
      setMessage({ type: "success", text: "Failed media job queued for retry." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function runJob(job: MediaJobPayload) {
    setSaving(true);
    setMessage(null);
    try {
      const saved = await runMediaJobNow(job.id);
      setMediaJobs((current) => [saved, ...current.filter((item) => item.id !== saved.id)].slice(0, 20));
      setMessage({ type: saved.status === "succeeded" ? "success" : "error", text: `Media job ${saved.status}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function bulkQueueVisibleDerivatives() {
    const imageIds = documents.filter((item) => item.media?.is_image).map((item) => item.id);
    if (!imageIds.length) {
      setMessage({ type: "error", text: "No image documents are visible in the current list." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const payload = await bulkDocumentAction({ action: "queue_derivatives", asset_ids: imageIds, force: true });
      setDocuments((current) => mergeDocuments(current, payload.documents));
      setMessage({ type: "success", text: `Bulk derivative queue completed for ${imageIds.length} visible image(s).` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function invalidateCdn(asset: AdminFileAsset) {
    if (asset.visibility !== "public") {
      setMessage({ type: "error", text: "Only public documents need CDN invalidation." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const row = await queueCDNInvalidation(asset.id, "Manual invalidation from document manager");
      setCdnInvalidations((current) => [row, ...current.filter((item) => item.id !== row.id)].slice(0, 10));
      setMessage({ type: "success", text: `CDN invalidation ${row.status}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function processCdnQueue() {
    setSaving(true);
    setMessage(null);
    try {
      await processCDNInvalidations(25);
      const rows = await fetchCDNInvalidations({ limit: 10 });
      setCdnInvalidations(rows.results);
      setMessage({ type: "success", text: "CDN invalidation queue processed." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function applyLifecyclePolicyDryRun() {
    setSaving(true);
    setMessage(null);
    try {
      await applyStorageLifecyclePolicy(false);
      const policy = await fetchStorageLifecyclePolicy();
      setStorageLifecyclePolicy(policy);
      setMessage({ type: "success", text: "Storage lifecycle policy dry-run completed." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function runBillingAction(action: "snapshot" | "emit") {
    setSaving(true);
    setMessage(null);
    try {
      await runMediaBillingAction(action, 25);
      const payload = await fetchMediaBillingEvents({ limit: 10 });
      setMediaBillingEvents(payload.results);
      setMessage({ type: "success", text: `Media billing ${action} completed.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }
  async function runReviewReminderJob(dryRun = false) {
    setSaving(true);
    setMessage(null);
    try {
      const payload = await runDocumentReviewReminders(14, dryRun);
      setReviewReminderPreview(payload);
      setMessage({ type: "success", text: dryRun ? `Reminder preview found ${payload.scanned_assets} document(s).` : `Created ${payload.created_count} reminder notification(s).` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function replayProviderEventLog(row: DirectUploadProviderEventLogPayload) {
    setSaving(true);
    setMessage(null);
    try {
      const payload = await replayDirectUploadProviderEvent(row.id);
      setProviderEventLogs((current) => [payload.event, ...current.filter((item) => item.id !== payload.event.id)].slice(0, 10));
      setMessage({ type: "success", text: `Provider event replay finished with status ${payload.event.status}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }

  async function deliverAuditReport(dryRun = true) {
    setSaving(true);
    setMessage(null);
    try {
      const row = await runMediaAuditReportDelivery({ days: 30, dry_run: dryRun });
      setMediaAuditDeliveries((current) => [row, ...current.filter((item) => item.id !== row.id)].slice(0, 10));
      setMessage({ type: row.status === "failed" ? "error" : "success", text: `Audit report delivery ${row.status}.` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }


  async function handleMetadataCsvImport(dryRun = true, force = false) {
    if (!metadataCsvFile) {
      setMessage({ type: "error", text: "Select a metadata CSV file first." });
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const payload = await importDocumentMetadataCsv(metadataCsvFile, dryRun, force);
      if (!dryRun && !payload.errors.length && (!payload.conflict_count || force)) {
        const rows = await fetchDocuments({ q: query, visibility: visibilityFilter, limit: 250 });
        setDocuments(rows);
      }
      setMessage({ type: payload.errors.length || payload.conflict_count ? "error" : "success", text: `${dryRun ? "Metadata import preview" : "Metadata import"}: ${payload.updated} update(s), ${payload.skipped} skipped, ${payload.conflict_count || 0} conflict(s), ${payload.errors.length} error(s).${payload.conflict_count && !force ? " Use force import only after checking stale rows." : ""}` });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setSaving(false);
    }
  }


  async function copyUrl(asset: AdminFileAsset) {
    const url = asset.url ?? asset.local_admin_url;
    if (!url) {
      setMessage({ type: "error", text: "This document does not currently expose a URL." });
      return;
    }
    await navigator.clipboard.writeText(url);
    setMessage({ type: "success", text: "Document URL copied." });
  }

  if (loading) {
    return (
      <main className="mx-auto max-w-6xl px-6 py-10">
        <div className="rounded-3xl border border-slate-200 bg-white p-8 shadow-sm">
          <p className="text-sm font-medium text-slate-600">Loading document manager...</p>
        </div>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      <header className="flex flex-col gap-4 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:flex-row md:items-center md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Document management</p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-950">{tenant?.name ?? "Institution documents"}</h1>
          <p className="mt-2 text-sm text-slate-600">
            Upload, classify, publish, and reuse files across UGC disclosures, public notices, academics, theme assets, and future website areas.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href="/dashboard">
            Dashboard
          </Link>
          <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 disabled:text-slate-400" type="button" disabled={saving} onClick={bulkQueueVisibleDerivatives}>
            Bulk queue images
          </button>
          <a className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href={documentMetadataCsvUrl({ limit: 5000 })}>
            Export metadata CSV
          </a>
          <Link className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800" href="/dashboard/disclosures">
            UGC workflow
          </Link>
        </div>
      </header>

      {message ? <div className="mt-6"><EditorAlert tone={message.type === "success" ? "success" : "error"}>{message.text}</EditorAlert></div> : null}

      <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-4 text-sm text-slate-600 shadow-sm">
        Restricted files: {canViewRestricted ? "your role can review all restricted documents" : "you can only download restricted files you own or uploaded"}. Direct uploads use the configured storage path when available; standard uploads remain available.
      </section>

      <section className="mt-6 grid gap-4 md:grid-cols-5">
        <MetricCard label="Documents" value={String(stats.total)} helper="Current filtered list" />
        <MetricCard label="Public" value={String(stats.publicCount)} helper={`Downloads: ${maintenance?.assets.public_downloads ?? stats.publicDownloads}`} />
        <MetricCard label="Private" value={String(stats.privateCount)} helper="Institution-only records" />
        <MetricCard label="Derivative queue" value={String(maintenance?.derivatives.assets_needing_generation ?? stats.imagesNeedingDerivatives)} helper={`${maintenance?.derivatives.generated_count ?? 0} generated variants`} />
        <MetricCard label="Media jobs" value={String(maintenance?.jobs?.status_counts?.queued ?? mediaJobs.filter((job) => job.status === "queued").length)} helper={`${maintenance?.jobs?.status_counts?.failed ?? mediaJobs.filter((job) => job.status === "failed").length} failed`} />
      </section>

      {maintenance ? (
        <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-950">Media delivery health</h2>
              <p className="mt-1 text-sm text-slate-600">
                {maintenance.assets.images} image asset(s), {maintenance.derivatives.variant_count} planned/generated variant(s), {formatBytes(maintenance.derivatives.total_size_bytes)} derivative storage, {Number(maintenance.storage.missing_source_count || 0)} missing source file(s), {maintenance.assets.archived_physical_pending_delete ?? 0} archived file(s) retained.
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Storage provider: {storageHealth?.configured_backend || "unknown"} · status {storageHealth?.status || "unknown"} · direct uploads {(storageHealth?.direct_uploads?.status as string | undefined) || "unknown"}
              </p>
            </div>
            <p className="text-xs text-slate-500">Last checked {formatDate(maintenance.generated_at)}</p>
          </div>
        </section>
      ) : null}

      {mediaAnalytics ? (
        <section className="mt-6 grid gap-4 md:grid-cols-3">
          <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-950">Quota and analytics</h2>
            <p className="mt-2 text-sm text-slate-600">Quota status: <strong>{mediaAnalytics.quota.status}</strong></p>
            <p className="mt-1 text-sm text-slate-600">Storage used: {formatBytes(mediaAnalytics.quota.usage.total_size_bytes)} across {mediaAnalytics.quota.usage.file_count} file(s).</p>
            <p className="mt-1 text-sm text-slate-600">Downloads in last {mediaAnalytics.period.days} days: {mediaAnalytics.downloads.period_total}</p>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-950">CDN invalidation</h2>
            <p className="mt-2 text-sm text-slate-600">Recent requests: {cdnInvalidations.length}</p>
            <p className="mt-1 text-xs text-slate-500">{cdnInvalidations[0] ? `${cdnInvalidations[0].provider} · ${cdnInvalidations[0].status}` : "No invalidation requests yet."}</p>
            <button className="mt-3 rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 disabled:text-slate-400" type="button" disabled={saving} onClick={processCdnQueue}>Process queue</button>
          </div>
          <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-950">Restricted access reviews</h2>
            <p className="mt-2 text-sm text-slate-600">Pending/recent requests: {restrictedAccessRequests.length}</p>
            <p className="mt-1 text-xs text-slate-500">{restrictedAccessRequests[0] ? `${restrictedAccessRequests[0].asset_filename || "Document"} · ${restrictedAccessRequests[0].status}` : "No restricted access requests yet."}</p>
          </div>
        </section>
      ) : null}


      <section className="mt-6 grid gap-4 lg:grid-cols-2">
        <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-950">Owner review reminders</h2>
          <p className="mt-1 text-sm text-slate-600">Due or expired documents in the next 14 days: {reviewReminderPreview?.scanned_assets ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">Recipients: {reviewReminderPreview?.recipient_count ?? 0} · emails sent: {reviewReminderPreview?.email_sent_count ?? 0}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 disabled:text-slate-400" type="button" disabled={saving} onClick={() => runReviewReminderJob(true)}>Preview</button>
            <button className="rounded-xl border border-amber-200 px-3 py-2 text-xs font-semibold text-amber-700 disabled:text-slate-400" type="button" disabled={saving} onClick={() => runReviewReminderJob(false)}>Send reminders</button>
          </div>
        </div>
        <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-950">Metadata import/export</h2>
          <p className="mt-1 text-sm text-slate-600">Bulk-edit category, owner, lifecycle, review/expiry, and public metadata through CSV.</p>
          <input className="mt-3 block w-full rounded-xl border border-slate-300 px-3 py-2 text-xs" type="file" accept=".csv,text/csv" onChange={(event) => setMetadataCsvFile(event.target.files?.[0] ?? null)} />
          <div className="mt-3 flex flex-wrap gap-2">
            <a className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href={documentMetadataTemplateCsvUrl()}>Template</a>
            <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 disabled:text-slate-400" type="button" disabled={saving || !metadataCsvFile} onClick={() => handleMetadataCsvImport(true)}>Preview import</button>
            <button className="rounded-xl border border-emerald-200 px-3 py-2 text-xs font-semibold text-emerald-700 disabled:text-slate-400" type="button" disabled={saving || !metadataCsvFile} onClick={() => handleMetadataCsvImport(false)}>Apply import</button>
          </div>
        </div>
      </section>

      {mediaJobs.length ? (
        <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-col gap-1 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-950">Recent media jobs</h2>
              <p className="text-sm text-slate-600">Queued derivative and maintenance work can be processed from this panel.</p>
            </div>
          </div>
          <div className="mt-4 grid gap-3">
            {mediaJobs.slice(0, 8).map((job) => (
              <div key={job.id} className="flex flex-col gap-3 rounded-2xl border border-slate-200 p-3 md:flex-row md:items-center md:justify-between">
                <div>
                  <p className="text-sm font-semibold text-slate-900">{job.job_type.replaceAll("_", " ")} · {job.asset_filename || "tenant job"}</p>
                  <p className="mt-1 text-xs text-slate-500">Status: {job.status} · attempts {job.attempts}/{job.max_attempts}{job.last_error ? ` · ${job.last_error}` : ""}</p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 disabled:text-slate-400" disabled={saving || job.status !== "queued"} type="button" onClick={() => runJob(job)}>Run now</button>
                  <button className="rounded-xl border border-amber-200 px-3 py-2 text-xs font-semibold text-amber-700 disabled:text-slate-400" disabled={saving || !job.can_retry} type="button" onClick={() => retryJob(job)}>Retry</button>
                </div>
              </div>
            ))}
          </div>
        </section>
      ) : null}


      {(directUploadSessions.length || storageHealth) ? (
        <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-col gap-1 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-950">Large-file upload sessions</h2>
              <p className="text-sm text-slate-600">Use this area when a configured storage provider supports large direct uploads. Standard document upload remains available below.</p>
            </div>
            <span className="rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700">{(storageHealth?.direct_uploads?.status as string | undefined) || "unknown"}</span>
          </div>
          {directUploadSessions.length ? (
            <div className="mt-4 grid gap-3">
              {directUploadSessions.slice(0, 5).map((session) => (
                <div key={session.id} className="flex flex-col gap-3 rounded-2xl border border-slate-200 p-3 md:flex-row md:items-center md:justify-between">
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{session.original_filename} · {session.provider}</p>
                    <p className="mt-1 text-xs text-slate-500">Status: {session.status} · scan {session.scan_status || "pending"} · expires {formatDate(session.expires_at)}{session.error_message ? ` · ${session.error_message}` : ""}</p>
                    {session.provider_event_completed_at ? <p className="mt-1 text-xs text-slate-500">Provider event: {session.provider_event_reference || "received"} · {formatDate(session.provider_event_completed_at)}</p> : null}
                    {session.upload_url ? <p className="mt-1 break-all text-xs text-slate-500">Upload URL ready</p> : null}
                  </div>
                  <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 disabled:text-slate-400" disabled={saving || session.status !== "prepared"} type="button" onClick={() => completeDirectUpload(session)}>Complete metadata</button>
                </div>
              ))}
            </div>
          ) : <p className="mt-4 text-sm text-slate-500">No direct-upload sessions yet.</p>}
        </section>
      ) : null}

      {lifecycleEvents.length ? (
        <section className="mt-6 rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
            <div>
              <h2 className="text-lg font-semibold text-slate-950">Media lifecycle audit</h2>
              <p className="text-sm text-slate-600">Recent document upload, replacement, download, derivative, retention, and job events.</p>
            </div>
            <a className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href={documentLifecycleEventsCsvUrl({ limit: 1000 })}>Export CSV</a>
          </div>
          <div className="mt-4 grid gap-3">
            {lifecycleEvents.slice(0, 8).map((event) => (
              <div key={event.id} className="rounded-2xl border border-slate-200 p-3">
                <p className="text-sm font-semibold text-slate-900">{event.event_type.replaceAll("_", " ")} · {event.actor_name || event.actor_email || "System"}</p>
                <p className="mt-1 text-xs text-slate-500">{formatDate(event.created_at)}{event.note ? ` · ${event.note}` : ""}</p>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      <section className="mt-6 grid gap-6 lg:grid-cols-[0.95fr_1.55fr]">
        <form className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm" onSubmit={handleUpload}>
          <h2 className="text-xl font-semibold text-slate-950">Upload document</h2>
          <p className="mt-1 text-sm text-slate-600">Files are stored separately for each institution. Public visibility should be used only for documents intended for the public website.</p>

          <div className="mt-5 space-y-4">
            <label className="block text-sm font-medium text-slate-700">
              File
              <input id="document-file-input" className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" type="file" onChange={onFileChange} />
            </label>
            <label className="block text-sm font-medium text-slate-700">
              Visibility
              <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={uploadVisibility} onChange={(event) => setUploadVisibility(event.target.value as DocumentVisibility)}>
                <option value="tenant_private">Institution private</option>
                <option value="restricted">Restricted</option>
                <option value="public" disabled={!canPublish}>Public</option>
              </select>
            </label>
            <MetadataFields
              title={metadataTitle}
              category={metadataCategory}
              notes={metadataNotes}
              tags={metadataTags}
              categories={categories}
              onTitleChange={setMetadataTitle}
              onCategoryChange={setMetadataCategory}
              onNotesChange={setMetadataNotes}
              onTagsChange={setMetadataTags}
            />
          </div>

          <button className="mt-5 w-full rounded-xl bg-slate-950 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-400" disabled={saving || !canUpload} type="submit">
            {saving ? "Saving..." : "Upload document"}
          </button>
          <button className="mt-3 w-full rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700 disabled:cursor-not-allowed disabled:text-slate-400" disabled={saving || !canUpload || !uploadFile} type="button" onClick={prepareSelectedDirectUpload}>
            Prepare direct-to-cloud upload
          </button>
          {!canUpload ? <p className="mt-3 text-xs text-red-700">Your current role cannot upload documents.</p> : null}
        </form>

        <section className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
            <div>
              <h2 className="text-xl font-semibold text-slate-950">Document library</h2>
              <p className="mt-1 text-sm text-slate-600">Filter institution files and update title, category, notes or visibility.</p>
            </div>
            <div className="flex flex-col gap-3 md:flex-row">
              <input className="rounded-xl border border-slate-300 px-3 py-2 text-sm" placeholder="Search filename, type, checksum" value={query} onChange={(event) => setQuery(event.target.value)} />
              <select className="rounded-xl border border-slate-300 px-3 py-2 text-sm" value={visibilityFilter} onChange={(event) => setVisibilityFilter(event.target.value as DocumentVisibility | "")}>
                {VISIBILITY_OPTIONS.map((option) => (
                  <option key={option.label} value={option.value}>{option.label}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="mt-5 space-y-4">
            {sortedDocuments.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-600">No documents found.</div>
            ) : (
              sortedDocuments.map((asset) => (
                <article key={asset.id} className="rounded-2xl border border-slate-200 p-4">
                  <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="break-all text-base font-semibold text-slate-950">{asset.original_filename}</h3>
                        <StatusBadge value={asset.visibility} />
                        <StatusBadge value={asset.lifecycle_status || "active"} />
                      </div>
                      <p className="mt-1 text-xs text-slate-500">
                        {asset.mime_type || "Unknown type"} · {formatBytes(asset.size_bytes)} · Uploaded {formatDate(asset.created_at)} · v{asset.version_number || 1}
                      </p>
                      <p className="mt-1 break-all text-xs text-slate-500">Path: {asset.storage_path}</p>
                      {asset.checksum ? <p className="mt-1 break-all text-xs text-slate-500">SHA-256: {asset.checksum}</p> : null}
                      {asset.uploaded_by_email ? <p className="mt-1 text-xs text-slate-500">Uploaded by: {asset.uploaded_by_name || asset.uploaded_by_email}</p> : null}
                      {asset.media?.is_image ? <p className="mt-1 text-xs text-slate-500">Image: {imageDimensionLabel(asset)} · derivatives: {derivativeSummaryLabel(asset)}</p> : null}
                      {asset.document_owner_email ? <p className="mt-1 text-xs text-slate-500">Owner: {asset.document_owner_name || asset.document_owner_email}</p> : null}
                      {(asset.review_due_at || asset.expires_at) ? (
                        <p className="mt-1 text-xs text-slate-500">Review due: {formatDateOnly(asset.review_due_at)} · Expires: {formatDateOnly(asset.expires_at)}</p>
                      ) : null}
                      <div className="mt-2 flex flex-wrap gap-2 text-xs text-slate-600">
                        <span className="rounded-full bg-slate-100 px-2 py-1">Category: {asset.category_name || "Not set"}</span>
                        <span className="rounded-full bg-slate-100 px-2 py-1">Attached to disclosures: {asset.disclosure_attachment_count}</span>
                        <span className="rounded-full bg-slate-100 px-2 py-1">Lifecycle: {(asset.governance?.review_status || asset.lifecycle_status || "active").replaceAll("_", " ")}</span>
                        <span className="rounded-full bg-slate-100 px-2 py-1">Versions: {asset.version_history?.length ? `${asset.version_number || 1} current + ${asset.version_history.length} previous` : `v${asset.version_number || 1}`}</span>
                        <span className="rounded-full bg-slate-100 px-2 py-1">Public downloads: {asset.public_download_count || 0}</span>
                        {asset.archive_retention_until ? <span className="rounded-full bg-amber-50 px-2 py-1 text-amber-700">Retain until: {formatDate(asset.archive_retention_until)}</span> : null}
                        {asset.governance?.security_scan ? (
                          <span className={`rounded-full px-2 py-1 ${asset.governance.security_scan.status === "clean" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                            Scan: {asset.governance.security_scan.status || "unknown"}
                          </span>
                        ) : null}
                        {asset.governance ? (
                          <span className="rounded-full bg-slate-100 px-2 py-1">Public URL: {asset.governance.public_url_status.replaceAll("_", " ")}</span>
                        ) : null}
                        {asset.governance?.alt_text_required ? (
                          <span className={`rounded-full px-2 py-1 ${asset.governance.has_required_alt_text ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"}`}>
                            Alt text: {asset.governance.has_required_alt_text ? "ready" : "missing"}
                          </span>
                        ) : null}
                        {asset.governance?.image_dimensions_status ? (
                          <span className={`rounded-full px-2 py-1 ${asset.governance.image_dimensions_status === "readable" ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                            Dimensions: {asset.governance.image_dimensions_status}
                          </span>
                        ) : null}
                        {asset.governance?.derivative_status ? (
                          <span className={`rounded-full px-2 py-1 ${asset.governance.derivative_status.generated_count ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"}`}>
                            Derivatives: {derivativeSummaryLabel(asset)}
                          </span>
                        ) : null}
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {(asset.url || asset.local_admin_url) ? (
                        <a className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" href={asset.url ?? asset.local_admin_url ?? "#"} rel="noreferrer" target="_blank">
                          Open
                        </a>
                      ) : null}
                      <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => copyUrl(asset)}>
                        Copy URL
                      </button>
                      {asset.visibility === "public" ? (
                        <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => invalidateCdn(asset)}>
                          Invalidate CDN
                        </button>
                      ) : null}
                      <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => openAuthorisedDownload(asset)}>
                        Download via API
                      </button>
                      <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => startReplacement(asset)}>
                        Replace file
                      </button>
                      {asset.media?.is_image ? (
                        <>
                          <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => queueDerivatives(asset)}>
                            Queue derivatives
                          </button>
                          <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => generateDerivatives(asset)}>
                            Generate derivatives
                          </button>
                          <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => enqueueDerivativeJob(asset)}>
                            Generate async
                          </button>
                        </>
                      ) : null}
                      <button className="rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700 hover:border-blue-400 hover:text-blue-700" type="button" onClick={() => startEdit(asset)}>
                        Edit
                      </button>
                      <button className="rounded-xl border border-amber-200 px-3 py-2 text-xs font-semibold text-amber-700 hover:bg-amber-50 disabled:cursor-not-allowed disabled:text-slate-400" disabled={!canArchive || asset.lifecycle_status === "archived"} type="button" onClick={() => archiveSelectedDocument(asset)}>
                        Archive
                      </button>
                      <button className="rounded-xl border border-red-200 px-3 py-2 text-xs font-semibold text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:text-slate-400" disabled={!canArchive} type="button" onClick={() => removeDocument(asset)}>
                        Delete
                      </button>
                    </div>
                  </div>

                  {replacingId === asset.id ? (
                    <div className="mt-4 rounded-2xl bg-amber-50 p-4">
                      <h4 className="text-sm font-semibold text-slate-900">Replace current file</h4>
                      <p className="mt-1 text-xs text-slate-600">The current document record and public page references remain the same. Previous file metadata is saved in version history. URL preservation requires the same file extension.</p>
                      <div className="mt-3 grid gap-3 md:grid-cols-2">
                        <label className="block text-sm font-medium text-slate-700">
                          Replacement file
                          <input className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm" type="file" onChange={(event) => setReplacementFile(event.target.files?.[0] ?? null)} />
                        </label>
                        <label className="block text-sm font-medium text-slate-700">
                          Change reason
                          <input className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm" value={replacementReason} onChange={(event) => setReplacementReason(event.target.value)} placeholder="Corrected version / updated notice" />
                        </label>
                      </div>
                      <div className="mt-4 flex flex-wrap gap-2">
                        <button className="rounded-xl bg-amber-700 px-4 py-2 text-sm font-semibold text-white hover:bg-amber-800 disabled:bg-slate-400" disabled={saving} type="button" onClick={() => saveReplacement(asset)}>
                          Save replacement
                        </button>
                        <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" type="button" onClick={cancelReplacement}>
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : null}

                  {editingId === asset.id ? (
                    <div className="mt-4 rounded-2xl bg-slate-50 p-4">
                      <div className="grid gap-4 md:grid-cols-2">
                        <label className="block text-sm font-medium text-slate-700">
                          Visibility
                          <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={editVisibility} onChange={(event) => setEditVisibility(event.target.value as DocumentVisibility)}>
                            <option value="tenant_private">Institution private</option>
                            <option value="restricted">Restricted</option>
                            <option value="public" disabled={!canPublish}>Public</option>
                          </select>
                        </label>
                        <label className="block text-sm font-medium text-slate-700">
                          Document owner
                          <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={editOwner} onChange={(event) => setEditOwner(event.target.value)}>
                            <option value="">No owner assigned</option>
                            {ownerOptions.map((owner) => <option key={owner.id} value={owner.id}>{owner.name || owner.email}</option>)}
                          </select>
                        </label>
                        <label className="block text-sm font-medium text-slate-700">
                          Lifecycle status
                          <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={editLifecycleStatus} onChange={(event) => setEditLifecycleStatus(normalizeLifecycleStatus(event.target.value))}>
                            <option value="active">Active</option>
                            <option value="review_due">Review due</option>
                            <option value="expired">Expired</option>
                            <option value="archived">Archived</option>
                          </select>
                        </label>
                        <label className="block text-sm font-medium text-slate-700">
                          Review due date
                          <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" type="date" value={editReviewDueAt} onChange={(event) => setEditReviewDueAt(event.target.value)} />
                        </label>
                        <label className="block text-sm font-medium text-slate-700">
                          Expiry date
                          <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" type="date" value={editExpiresAt} onChange={(event) => setEditExpiresAt(event.target.value)} />
                        </label>
                        <MetadataFields
                          title={editTitle}
                          category={editCategory}
                          notes={editNotes}
                          tags={editTags}
                          compact
                          categories={categories}
                          onTitleChange={setEditTitle}
                          onCategoryChange={setEditCategory}
                          onNotesChange={setEditNotes}
                          onTagsChange={setEditTags}
                        />
                      </div>
                      <div className="mt-4 flex flex-wrap gap-2">
                        <button className="rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800 disabled:bg-slate-400" disabled={saving} type="button" onClick={() => saveEdit(asset)}>
                          Save changes
                        </button>
                        <button className="rounded-xl border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-700" type="button" onClick={cancelEdit}>
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : null}
                </article>
              ))
            )}
          </div>
        </section>
      </section>
    </main>
  );
}

function MetadataFields({
  title,
  category,
  notes,
  tags,
  compact = false,
  categories,
  onTitleChange,
  onCategoryChange,
  onNotesChange,
  onTagsChange,
}: {
  title: string;
  category: string;
  notes: string;
  tags: string;
  compact?: boolean;
  categories: DocumentCategoryOption[];
  onTitleChange: (value: string) => void;
  onCategoryChange: (value: string) => void;
  onNotesChange: (value: string) => void;
  onTagsChange: (value: string) => void;
}) {
  return (
    <>
      <label className="block text-sm font-medium text-slate-700">
        Title / label
        <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={title} onChange={(event) => onTitleChange(event.target.value)} placeholder="Annual Report 2024" />
      </label>
      <label className="block text-sm font-medium text-slate-700">
        Category
        <select className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={category} onChange={(event) => onCategoryChange(event.target.value)}>
          <option value="">No category</option>
          {categories.map((option) => <option key={option.id} value={option.id}>{option.name}</option>)}
        </select>
      </label>
      <label className={`block text-sm font-medium text-slate-700 ${compact ? "md:col-span-2" : ""}`}>
        Tags
        <input className="mt-1 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={tags} onChange={(event) => onTagsChange(event.target.value)} placeholder="ugc, annual-report, 2024" />
      </label>
      <label className={`block text-sm font-medium text-slate-700 ${compact ? "md:col-span-2" : ""}`}>
        Notes
        <textarea className="mt-1 min-h-20 w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" value={notes} onChange={(event) => onNotesChange(event.target.value)} placeholder="Internal note for this file" />
      </label>
    </>
  );
}

function MetricCard({ label, value, helper }: { label: string; value: string; helper: string }) {
  return (
    <div className="rounded-3xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-2xl font-bold text-slate-950">{value}</p>
      <p className="mt-1 text-xs text-slate-500">{helper}</p>
    </div>
  );
}


function derivativeSummaryLabel(asset: AdminFileAsset): string {
  const status = asset.governance?.derivative_status;
  if (status) {
    return `${status.generated_count}/${status.variant_count} generated${status.queued_count ? `, ${status.queued_count} queued` : ""}${status.failed_count ? `, ${status.failed_count} failed` : ""}`;
  }
  const variants = asset.media?.responsive?.variants ?? [];
  const generated = variants.filter((variant) => variant.status === "generated").length;
  return `${generated}/${variants.length} generated`;
}

function imageDimensionLabel(asset: AdminFileAsset): string {
  const image = asset.media?.image ?? asset.governance?.image;
  if (!image) return "not detected";
  if (typeof image.width === "number" && typeof image.height === "number") {
    return `${image.width}×${image.height}px${image.orientation ? ` · ${image.orientation}` : ""}`;
  }
  return image.status || "not detected";
}

function buildMetadata(title: string, notes: string, tags: string): Record<string, unknown> {
  return {
    title: title.trim(),
    notes: notes.trim(),
    tags: tags.split(",").map((tag) => tag.trim()).filter(Boolean),
  };
}

function readMetadataString(metadata: Record<string, unknown>, key: string): string {
  const value = metadata?.[key];
  return typeof value === "string" ? value : "";
}

function readTags(metadata: Record<string, unknown>): string {
  const value = metadata?.tags;
  return Array.isArray(value) ? value.filter((item) => typeof item === "string").join(", ") : "";
}

function normalizeVisibility(value: string): DocumentVisibility {
  if (value === "public" || value === "restricted" || value === "tenant_private") return value;
  return "tenant_private";
}

function normalizeLifecycleStatus(value: string): DocumentLifecycleFormStatus {
  if (value === "active" || value === "review_due" || value === "expired" || value === "archived") return value;
  return "active";
}

function usageWarningText(usage: Array<{ type: string; label: string }>): string {
  const sample = usage.slice(0, 4).map((item) => `${item.type}: ${item.label}`).join("; ");
  return `This file is currently used in ${usage.length} place(s). Remove those references first. ${sample}`;
}

function mergeDocuments(items: AdminFileAsset[], incoming: AdminFileAsset[]): AdminFileAsset[] {
  return incoming.reduce((current, item) => upsertById(current, item), items);
}

function upsertById<T extends { id: string }>(items: T[], saved: T): T[] {
  const exists = items.some((item) => item.id === saved.id);
  if (!exists) return [saved, ...items];
  return items.map((item) => (item.id === saved.id ? saved : item));
}

function formatDate(value: string | null): string {
  if (!value) return "Not available";
  return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function formatDateOnly(value: string | null): string {
  if (!value) return "Not set";
  return new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" }).format(new Date(value));
}

function errorMessage(error: unknown): string {
  return normalizeEditorError(error, "Unexpected error while processing the document request.");
}
