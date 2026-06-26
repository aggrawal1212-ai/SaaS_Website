"use client";

import { useMemo, useState } from "react";
import type { PublicStructuredPageDetail } from "../../../../lib/public-site";
import { publicAssetUrl } from "../../../../lib/public-site";
import { PublicOptimizedImage, PUBLIC_IMAGE_SIZE_HINTS } from "../../../../components/public-site/PublicOptimizedImage";

type JsonRecord = Record<string, unknown>;

type Block = PublicStructuredPageDetail["rendered_blocks"][number];

type PersonRow = {
  name: string;
  designation: string;
  email: string;
  mobile: string;
  employee_code: string;
  teaching_years: string;
  profile_type: string;
  qualification: string;
  specialization: string;
  research_area: string;
  teaching_subjects: string;
  office_room: string;
  profile_url: string;
  photo_url: string;
  extra_data: JsonRecord;
};

function asRecord(value: unknown): JsonRecord {
  return value && typeof value === "object" && !Array.isArray(value)
    ? (value as JsonRecord)
    : {};
}

function asString(value: unknown): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value.trim();
  if (typeof value === "number" || typeof value === "boolean")
    return String(value);
  return "";
}

function asRows(value: unknown): JsonRecord[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((item) => {
      if (item && typeof item === "object" && !Array.isArray(item))
        return item as JsonRecord;
      if (typeof item === "string") return { value: item };
      return {};
    })
    .filter((item) => Object.keys(item).length > 0);
}

function labelFromKey(key: string): string {
  return key
    .replace(/_/g, " ")
    .replace(/-/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function valueAsText(value: unknown): string {
  if (typeof value === "string") return value;
  if (typeof value === "number" || typeof value === "boolean")
    return String(value);
  if (Array.isArray(value)) {
    return value
      .map((item) => valueAsText(item))
      .filter(Boolean)
      .join("\n");
  }
  if (value && typeof value === "object") {
    return Object.entries(value as JsonRecord)
      .filter(([, v]) => asString(v) || (Array.isArray(v) && v.length > 0))
      .map(([key, v]) => `${labelFromKey(key)}: ${valueAsText(v)}`)
      .join("\n");
  }
  return "";
}

function mediaUrl(value: unknown): string {
  if (
    typeof value === "string" &&
    (value.startsWith("http://") ||
      value.startsWith("https://") ||
      value.startsWith("/"))
  )
    return value;
  const record = asRecord(value);
  const candidate = asString(record.url || record.public_url || record.href);
  return candidate;
}

function safeHref(value: unknown): string {
  const href = asString(value);
  if (!href) return "";
  if (
    href.startsWith("http://") ||
    href.startsWith("https://") ||
    href.startsWith("/") ||
    href.startsWith("mailto:") ||
    href.startsWith("tel:")
  ) {
    return href;
  }
  return "";
}

function nonEmptyEntries(record: JsonRecord, hiddenKeys: string[] = []) {
  const hidden = new Set(hiddenKeys.map((item) => item.toLowerCase()));
  return Object.entries(record).filter(([key, value]) => {
    if (hidden.has(key.toLowerCase())) return false;
    if (Array.isArray(value)) return value.length > 0;
    if (value && typeof value === "object")
      return Object.keys(value as JsonRecord).length > 0;
    return asString(value).length > 0;
  });
}

function textLike(row: JsonRecord, keys: string[]): string {
  for (const key of keys) {
    const value = asString(row[key]);
    if (value) return value;
  }
  return "";
}

function personFromRow(row: JsonRecord): PersonRow {
  const extra = asRecord(row.extra_data);
  return {
    name: textLike(row, [
      "name",
      "full_name",
      "employee",
      "employee_name",
      "value",
    ]),
    designation: textLike(row, ["designation", "post"]),
    email: textLike(row, ["email", "e_mail"]),
    mobile: textLike(row, ["mobile", "phone", "contact"]),
    employee_code: textLike(row, ["employee_code", "employee_id", "code"]),
    teaching_years: textLike(row, ["teaching_years", "experience"]),
    profile_type: textLike(row, [
      "profile_type",
      "employee_category",
      "category",
    ]),
    qualification:
      textLike(row, ["qualification"]) || asString(extra.qualification),
    specialization:
      textLike(row, ["specialization", "specialisation"]) ||
      asString(extra.specialization || extra.specialisation),
    research_area:
      textLike(row, ["research_area", "research_areas"]) ||
      asString(extra.research_area || extra.research_areas),
    teaching_subjects:
      textLike(row, ["teaching_subjects"]) || asString(extra.teaching_subjects),
    office_room:
      textLike(row, ["office_room", "room"]) || asString(extra.office_room),
    profile_url:
      textLike(row, ["profile_url", "profile_link"]) ||
      asString(extra.profile_url),
    photo_url:
      textLike(row, ["photo_url", "photo"]) || asString(extra.photo_url),
    extra_data: extra,
  };
}

function Chip({ children }: { children: React.ReactNode }) {
  return (
    <span className="inline-flex rounded-full bg-slate-100 px-3 py-1 text-xs font-semibold text-slate-700 ring-1 ring-slate-200">
      {children}
    </span>
  );
}

function DetailItem({ label, value }: { label: string; value: unknown }) {
  const text = valueAsText(value);
  if (!text) return null;
  return (
    <div className="rounded-2xl bg-slate-50 p-4 ring-1 ring-slate-200">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
        {label}
      </p>
      <p className="mt-1 overflow-wrap-anywhere whitespace-pre-wrap text-sm leading-6 text-slate-800">
        {text}
      </p>
    </div>
  );
}

function Section({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-3xl bg-white p-5 shadow-sm ring-1 ring-slate-200 sm:p-6 md:p-8">
      <div className="mb-5 flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-950">{title}</h2>
          {subtitle ? (
            <p className="mt-1 text-sm leading-6 text-slate-600">{subtitle}</p>
          ) : null}
        </div>
      </div>
      {children}
    </section>
  );
}

function RecordGrid({
  record,
  hiddenKeys = [],
  emptyTitle = "No additional public details",
  emptyDescription = "No additional information has been published for this section yet.",
}: {
  record: JsonRecord;
  hiddenKeys?: string[];
  emptyTitle?: string;
  emptyDescription?: string;
}) {
  const entries = nonEmptyEntries(record, hiddenKeys);
  if (!entries.length) return <EmptyState title={emptyTitle} description={emptyDescription} />;
  return (
    <div className="grid gap-3 md:grid-cols-2">
      {entries.map(([key, value]) => (
        <DetailItem key={key} label={labelFromKey(key)} value={value} />
      ))}
    </div>
  );
}

function RepeaterCards({ rows }: { rows: JsonRecord[] }) {
  if (!rows.length) return null;
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {rows.map((row, index) => {
        const title =
          textLike(row, [
            "title",
            "name",
            "programme",
            "label",
            "document",
            "value",
          ]) || `Item ${index + 1}`;
        const href = safeHref(row.url || row.link || row.href || row.file_url);
        const entries = nonEmptyEntries(row, [
          "title",
          "name",
          "programme",
          "label",
          "document",
          "value",
          "url",
          "link",
          "href",
          "file_url",
        ]);
        return (
          <article
            key={`${title}-${index}`}
            className="rounded-2xl border border-slate-200 bg-slate-50 p-5"
          >
            <h3 className="text-base font-bold text-slate-950">{title}</h3>
            {entries.length ? (
              <div className="mt-3 grid gap-2 text-sm text-slate-700">
                {entries.map(([key, value]) => (
                  <p key={key}>
                    <span className="font-semibold">{labelFromKey(key)}:</span>{" "}
                    {valueAsText(value)}
                  </p>
                ))}
              </div>
            ) : null}
            {href ? (
              <a
                href={href}
                target={href.startsWith("http") ? "_blank" : undefined}
                rel="noreferrer"
                className="mt-4 inline-flex rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
              >
                Open link
              </a>
            ) : null}
          </article>
        );
      })}
    </div>
  );
}

function PersonCard({ person }: { person: PersonRow }) {
  const photo = safeHref(person.photo_url);
  const profile = safeHref(person.profile_url);
  return (
    <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="flex gap-4">
        <div className="flex h-16 w-16 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-slate-100 text-lg font-bold text-slate-500 ring-1 ring-slate-200">
          {photo ? (
            <PublicOptimizedImage
              src={photo}
              alt={person.name}
              className="h-full w-full object-cover"
              width={64}
              height={64}
              sizes={PUBLIC_IMAGE_SIZE_HINTS.logo}
            />
          ) : (
            person.name.slice(0, 1) || "P"
          )}
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="text-lg font-bold text-slate-950">
            {person.name || "Unnamed profile"}
          </h3>
          {person.designation ? (
            <p className="text-sm font-semibold text-blue-800">
              {person.designation}
            </p>
          ) : null}
          <div className="mt-2 flex flex-wrap gap-2">
            {person.profile_type ? (
              <Chip>{labelFromKey(person.profile_type)}</Chip>
            ) : null}
            {person.teaching_years ? (
              <Chip>{person.teaching_years} yrs experience</Chip>
            ) : null}
            {person.employee_code ? (
              <Chip>Code: {person.employee_code}</Chip>
            ) : null}
          </div>
        </div>
      </div>

      <div className="mt-4 grid gap-2 text-sm text-slate-700">
        {person.qualification ? (
          <p>
            <span className="font-semibold">Qualification:</span>{" "}
            {person.qualification}
          </p>
        ) : null}
        {person.specialization ? (
          <p>
            <span className="font-semibold">Specialization:</span>{" "}
            {person.specialization}
          </p>
        ) : null}
        {person.research_area ? (
          <p>
            <span className="font-semibold">Research area:</span>{" "}
            {person.research_area}
          </p>
        ) : null}
        {person.teaching_subjects ? (
          <p>
            <span className="font-semibold">Teaching:</span>{" "}
            {person.teaching_subjects}
          </p>
        ) : null}
        {person.office_room ? (
          <p>
            <span className="font-semibold">Office:</span> {person.office_room}
          </p>
        ) : null}
      </div>

      <div className="mt-4 flex flex-wrap gap-2">
        {person.email ? (
          <a
            href={`mailto:${person.email}`}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Email
          </a>
        ) : null}
        {person.mobile ? (
          <a
            href={`tel:${person.mobile}`}
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Call
          </a>
        ) : null}
        {profile ? (
          <a
            href={profile}
            target={profile.startsWith("http") ? "_blank" : undefined}
            rel="noreferrer"
            className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Profile
          </a>
        ) : null}
      </div>
    </article>
  );
}

function PeopleDirectory({ people }: { people: PersonRow[] }) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("all");
  const categories = useMemo(() => {
    const found = new Set<string>();
    for (const person of people) {
      const label =
        person.profile_type ||
        asString(person.extra_data.employee_category) ||
        "Other";
      if (label) found.add(label);
    }
    return Array.from(found).sort((a, b) => a.localeCompare(b));
  }, [people]);
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return people.filter((person) => {
      const categoryMatch =
        category === "all" ||
        (person.profile_type ||
          asString(person.extra_data.employee_category) ||
          "Other") === category;
      const haystack = [
        person.name,
        person.designation,
        person.email,
        person.mobile,
        person.qualification,
        person.specialization,
        person.research_area,
        person.office_room,
        person.employee_code,
      ]
        .join(" ")
        .toLowerCase();
      return categoryMatch && (!q || haystack.includes(q));
    });
  }, [people, query, category]);

  if (!people.length) {
    return (
      <p className="rounded-2xl bg-slate-50 p-5 text-sm text-slate-600 ring-1 ring-slate-200">
        No faculty or staff records have been added to this page yet.
      </p>
    );
  }

  return (
    <div>
      <div className="mb-5 grid gap-3 rounded-2xl bg-slate-50 p-4 ring-1 ring-slate-200 md:grid-cols-[1fr_220px]">
        <label className="block">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Search people
          </span>
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by name, designation, subject, research area..."
            className="mt-2 w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
          />
        </label>
        <label className="block">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Category
          </span>
          <select
            value={category}
            onChange={(event) => setCategory(event.target.value)}
            className="mt-2 w-full rounded-xl border border-slate-300 bg-white px-4 py-3 text-sm text-slate-900 outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
          >
            <option value="all">All</option>
            {categories.map((item) => (
              <option key={item} value={item}>
                {labelFromKey(item)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="mb-4 text-sm font-semibold text-slate-600">
        Showing {filtered.length} of {people.length} records
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        {filtered.map((person, index) => (
          <PersonCard
            key={`${person.employee_code || person.email || person.name}-${index}`}
            person={person}
          />
        ))}
      </div>
    </div>
  );
}

function DepartmentPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const contact = asRecord(content.contact);
  const extra = asRecord(content.department_extra_data);
  const people = asRows(content.faculty_members || content.people).map(
    personFromRow,
  );
  const programmes = asRows(content.programmes);
  const overview = asString(content.overview) || detail.page.content_body;
  const hod = asString(content.hod);
  const departmentCode = asString(content.department_code);

  return (
    <div className="grid gap-6">
      <Section
        title="Department profile"
        subtitle="A clean public profile generated from the institution's academic master data."
      >
        <div className="grid gap-4 md:grid-cols-4">
          <DetailItem label="Department code" value={departmentCode} />
          <DetailItem label="Head / coordinator" value={hod} />
          <DetailItem
            label="Faculty and staff"
            value={people.length ? `${people.length} listed` : ""}
          />
          <DetailItem label="School / faculty" value={extra.school_name} />
        </div>
        {overview ? (
          <p className="mt-6 whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : null}
      </Section>

      {asString(contact.email) ||
      asString(contact.phone) ||
      asString(extra.department_email) ||
      asString(extra.department_phone) ? (
        <Section title="Department contact">
          <div className="grid gap-4 md:grid-cols-2">
            <DetailItem
              label="Email"
              value={contact.email || extra.department_email}
            />
            <DetailItem
              label="Phone"
              value={contact.phone || extra.department_phone}
            />
          </div>
        </Section>
      ) : null}

      {programmes.length ? (
        <Section
          title="Programmes offered"
          subtitle="Programmes can later be connected with syllabus, intake, fee, and admission pages."
        >
          <RepeaterCards rows={programmes} />
        </Section>
      ) : null}

      <Section
        title="Faculty and staff directory"
        subtitle="Search and filter public profiles from the uploaded master data sheet."
      >
        <PeopleDirectory people={people} />
      </Section>

      <Section title="Additional department details">
        <RecordGrid
          record={extra}
          hiddenKeys={[
            "department_email",
            "department_phone",
            "display_order",
            "school_name",
          ]}
        />
      </Section>
    </div>
  );
}

function FacultyProfilePage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const person = personFromRow({
    name: content.name,
    designation: content.designation,
    department: content.department,
    email: content.email,
    profile_photo: content.profile_photo,
    specialization: content.specialization,
    research_area: content.research_area,
    qualification: content.qualification,
    publications: content.publications,
    extra_data: content,
  });
  const photo = mediaUrl(content.profile_photo) || person.photo_url;
  const publications = asRows(content.publications);
  return (
    <div className="grid gap-6">
      <Section title="Faculty profile">
        <div className="grid gap-6 md:grid-cols-[220px_1fr]">
          <div className="overflow-hidden rounded-3xl bg-slate-100 ring-1 ring-slate-200">
            {photo ? (
              <PublicOptimizedImage
                src={photo}
                alt={person.name}
                className="h-64 w-full object-cover"
                width={440}
                height={512}
                sizes="(min-width: 768px) 220px, 100vw"
              />
            ) : (
              <div className="flex h-64 items-center justify-center text-5xl font-bold text-slate-400">
                {person.name.slice(0, 1) || "F"}
              </div>
            )}
          </div>
          <div>
            <h2 className="text-3xl font-bold text-slate-950">
              {person.name || detail.page.title}
            </h2>
            {person.designation ? (
              <p className="mt-1 text-lg font-semibold text-blue-800">
                {person.designation}
              </p>
            ) : null}
            <div className="mt-5 grid gap-3 md:grid-cols-2">
              <DetailItem label="Department" value={content.department} />
              <DetailItem label="Email" value={person.email} />
              <DetailItem label="Qualification" value={person.qualification} />
              <DetailItem
                label="Specialization"
                value={person.specialization}
              />
              <DetailItem label="Research area" value={person.research_area} />
              <DetailItem
                label="Teaching subjects"
                value={person.teaching_subjects}
              />
            </div>
          </div>
        </div>
      </Section>
      {publications.length ? (
        <Section title="Publications">
          <RepeaterCards rows={publications} />
        </Section>
      ) : null}
      <Section title="Other details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "name",
            "designation",
            "department",
            "email",
            "profile_photo",
            "specialization",
            "research_area",
            "qualification",
            "publications",
          ]}
        />
      </Section>
    </div>
  );
}

function StaffDirectoryPage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const people = asRows(
    content.members || content.people || content.staff_members,
  ).map(personFromRow);
  return (
    <div className="grid gap-6">
      <Section
        title="Directory"
        subtitle={
          asString(content.office)
            ? `Office / section: ${asString(content.office)}`
            : undefined
        }
      >
        <PeopleDirectory people={people} />
      </Section>
    </div>
  );
}

function AuthorityProfilePage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const portrait = mediaUrl(content.portrait);
  return (
    <div className="grid gap-6">
      <Section title={asString(content.designation) || "Authority profile"}>
        <div className="grid gap-6 md:grid-cols-[220px_1fr]">
          <div className="overflow-hidden rounded-3xl bg-slate-100 ring-1 ring-slate-200">
            {portrait ? (
              <PublicOptimizedImage
                src={portrait}
                alt={asString(content.name)}
                className="h-64 w-full object-cover"
                width={440}
                height={512}
                sizes="(min-width: 768px) 220px, 100vw"
              />
            ) : (
              <div className="flex h-64 items-center justify-center text-5xl font-bold text-slate-400">
                {asString(content.name).slice(0, 1) || "A"}
              </div>
            )}
          </div>
          <div>
            <h2 className="text-3xl font-bold text-slate-950">
              {asString(content.name) || detail.page.title}
            </h2>
            {asString(content.designation) ? (
              <p className="mt-1 text-lg font-semibold text-blue-800">
                {asString(content.designation)}
              </p>
            ) : null}
            {asString(content.email) ? (
              <p className="mt-4 text-sm text-slate-700">
                <span className="font-semibold">Email:</span>{" "}
                {asString(content.email)}
              </p>
            ) : null}
            {asString(content.message) ? (
              <div className="mt-6 rounded-2xl bg-slate-50 p-5 text-base leading-8 text-slate-700 ring-1 ring-slate-200">
                {asString(content.message)}
              </div>
            ) : null}
          </div>
        </div>
      </Section>
    </div>
  );
}

function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-5 text-sm text-slate-600 shadow-sm shadow-slate-950/5">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-sm font-black text-blue-700 ring-1 ring-blue-100" aria-hidden="true">
        i
      </div>
      <p className="text-base font-bold text-slate-900">{title}</p>
      <p className="mt-1 leading-6">{description}</p>
    </div>
  );
}

function DocumentCards({
  rows,
  emptyTitle = "No public documents published yet",
  emptyDescription = "No public documents have been published for this section yet.",
}: {
  rows: JsonRecord[];
  emptyTitle?: string;
  emptyDescription?: string;
}) {
  if (!rows.length)
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {rows.map((row, index) => {
        const title =
          textLike(row, [
            "title",
            "name",
            "document",
            "label",
            "filename",
            "original_filename",
            "value",
          ]) || `Document ${index + 1}`;
        const href = safeHref(
          row.url || row.file_url || row.public_url || row.link || row.href,
        );
        const finalHref =
          href && href.startsWith("/") ? publicAssetUrl(href) : href;
        const entries = nonEmptyEntries(row, [
          "title",
          "name",
          "document",
          "label",
          "filename",
          "original_filename",
          "value",
          "url",
          "file_url",
          "public_url",
          "link",
          "href",
        ]);
        return (
          <article
            key={`${title}-${index}`}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-base font-bold text-slate-950">{title}</h3>
                {entries.length ? (
                  <div className="mt-3 grid gap-2 text-sm text-slate-700">
                    {entries.map(([key, value]) => (
                      <p key={key}>
                        <span className="font-semibold">
                          {labelFromKey(key)}:
                        </span>{" "}
                        {valueAsText(value)}
                      </p>
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
            {finalHref ? (
              <a
                href={finalHref}
                target={finalHref.startsWith("http") ? "_blank" : undefined}
                rel="noreferrer"
                className="mt-4 inline-flex rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
              >
                Open document
              </a>
            ) : (
              <p className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">
                File not linked
              </p>
            )}
          </article>
        );
      })}
    </div>
  );
}

function MemberCards({
  rows,
  emptyTitle = "No members listed yet",
  emptyDescription = "No public members or officers have been published for this section yet.",
}: {
  rows: JsonRecord[];
  emptyTitle?: string;
  emptyDescription?: string;
}) {
  if (!rows.length)
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  return <RepeaterCards rows={rows} />;
}

function LinkCards({
  rows,
  emptyTitle = "No public links published yet",
  emptyDescription = "No complaint, application, or statutory links have been published for this section yet.",
}: {
  rows: JsonRecord[];
  emptyTitle?: string;
  emptyDescription?: string;
}) {
  if (!rows.length)
    return <EmptyState title={emptyTitle} description={emptyDescription} />;
  return <RepeaterCards rows={rows} />;
}

function StatutoryOverviewPage({
  detail,
  bodyKeys,
  documentTitle,
  emptyDocumentDescription,
}: {
  detail: PublicStructuredPageDetail;
  bodyKeys: string[];
  documentTitle: string;
  emptyDocumentDescription: string;
}) {
  const content = asRecord(detail.page.structured_content);
  const overview =
    bodyKeys.map((key) => asString(content[key])).find(Boolean) ||
    detail.page.content_body;
  const documents = asRows(
    content.documents || content.disclosure_documents || content.reports,
  );
  const links = asRows(content.links || content.external_links);
  return (
    <div className="grid gap-6">
      <Section
        title="Overview"
        subtitle="Published statutory information for public reference."
      >
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="The public page is available, but the institution has not added descriptive content yet."
          />
        )}
      </Section>
      <Section
        title={documentTitle}
        subtitle="Only public documents are shown on the public website."
      >
        <DocumentCards
          rows={documents}
          emptyDescription={emptyDocumentDescription}
        />
      </Section>
      {links.length ? (
        <Section title="Important links">
          <LinkCards rows={links} />
        </Section>
      ) : null}
      <Section title="Additional details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            ...bodyKeys,
            "documents",
            "disclosure_documents",
            "reports",
            "links",
            "external_links",
          ]}
        />
      </Section>
    </div>
  );
}

function UgcPublicSelfDisclosurePage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  return (
    <StatutoryOverviewPage
      detail={detail}
      bodyKeys={["disclosure_body", "overview", "body"]}
      documentTitle="UGC public self-disclosure matrix"
      emptyDocumentDescription="The public self-disclosure matrix has not been published yet."
    />
  );
}

function DisclosurePage({ detail }: { detail: PublicStructuredPageDetail }) {
  return (
    <StatutoryOverviewPage
      detail={detail}
      bodyKeys={["disclosure_body", "overview", "body"]}
      documentTitle="Disclosure documents"
      emptyDocumentDescription="No public disclosure documents are linked to this page yet."
    />
  );
}

function IqacPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const members = asRows(
    content.members || content.committee || content.people,
  );
  const documents = asRows(
    content.documents ||
      content.minutes ||
      content.aqar_documents ||
      content.ssr_documents,
  );
  return (
    <div className="grid gap-6">
      <Section
        title="IQAC overview"
        subtitle="Internal Quality Assurance Cell profile and quality initiatives."
      >
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="IQAC overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="IQAC members">
        <MemberCards
          rows={members}
          emptyDescription="IQAC members have not been published yet."
        />
      </Section>
      <Section title="AQAR, SSR, minutes and reports">
        <DocumentCards
          rows={documents}
          emptyDescription="No public IQAC documents are linked yet."
        />
      </Section>
      <Section title="Additional IQAC details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "members",
            "committee",
            "people",
            "documents",
            "minutes",
            "aqar_documents",
            "ssr_documents",
          ]}
        />
      </Section>
    </div>
  );
}

function NaacPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const documents = asRows(
    content.documents || content.naac_documents || content.reports,
  );
  return (
    <div className="grid gap-6">
      <Section title="NAAC accreditation profile">
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="Grade / cycle" value={content.grade} />
          <DetailItem
            label="Accreditation year"
            value={content.year || content.accreditation_year}
          />
        </div>
        {overview ? (
          <p className="mt-6 whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : null}
      </Section>
      <Section title="NAAC documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No NAAC certificates, SSR, DVV, AQAR, or related public documents are linked yet."
        />
      </Section>
      <Section title="Additional NAAC details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "grade",
            "year",
            "accreditation_year",
            "overview",
            "documents",
            "naac_documents",
            "reports",
          ]}
        />
      </Section>
    </div>
  );
}

function NirfPage({ detail }: { detail: PublicStructuredPageDetail }) {
  return (
    <StatutoryOverviewPage
      detail={detail}
      bodyKeys={["overview", "body"]}
      documentTitle="NIRF documents"
      emptyDocumentDescription="No NIRF ranking data, submitted reports, or public documents are linked yet."
    />
  );
}

function AishePage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const documents = asRows(
    content.documents || content.certificates || content.reports,
  );
  return (
    <div className="grid gap-6">
      <Section
        title="AISHE profile"
        subtitle="All India Survey on Higher Education public details."
      >
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="AISHE code" value={content.aishe_code} />
          <DetailItem
            label="Institution category"
            value={content.institution_category || content.category}
          />
        </div>
      </Section>
      <Section title="AISHE documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No AISHE certificates or public reports are linked yet."
        />
      </Section>
      <Section title="Additional AISHE details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "aishe_code",
            "institution_category",
            "category",
            "documents",
            "certificates",
            "reports",
          ]}
        />
      </Section>
    </div>
  );
}

function RtiPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const pioDetails = asRows(
    content.pio_details || content.officers || content.contacts,
  );
  const applicationProcess =
    asString(
      content.application_process || content.process || content.overview,
    ) || detail.page.content_body;
  return (
    <div className="grid gap-6">
      <Section title="Public Information Officers">
        <MemberCards
          rows={pioDetails}
          emptyDescription="PIO/APIO details have not been published yet."
        />
      </Section>
      <Section title="RTI application process">
        {applicationProcess ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {applicationProcess}
          </p>
        ) : (
          <EmptyState
            title="Application process not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Additional RTI details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "pio_details",
            "officers",
            "contacts",
            "application_process",
            "process",
            "overview",
          ]}
        />
      </Section>
    </div>
  );
}

function GrievancePage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const process =
    asString(content.process || content.overview) || detail.page.content_body;
  const committee = asRows(
    content.committee || content.officers || content.members,
  );
  const links = asRows(
    content.links || content.complaint_links || content.portal_links,
  );
  return (
    <div className="grid gap-6">
      <Section title="Grievance redressal process">
        {process ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {process}
          </p>
        ) : (
          <EmptyState
            title="Process not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Committee / officers">
        <MemberCards
          rows={committee}
          emptyDescription="No grievance committee or officer details have been published yet."
        />
      </Section>
      <Section title="Complaint links">
        <LinkCards
          rows={links}
          emptyDescription="No online complaint links have been published yet."
        />
      </Section>
      <Section title="Additional grievance details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "process",
            "overview",
            "committee",
            "officers",
            "members",
            "links",
            "complaint_links",
            "portal_links",
          ]}
        />
      </Section>
    </div>
  );
}

function CommitteePage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview =
    asString(content.overview || content.body) || detail.page.content_body;
  const members = asRows(
    content.members || content.committee || content.people,
  );
  const documents = asRows(
    content.documents || content.orders || content.minutes || content.reports,
  );
  return (
    <div className="grid gap-6">
      <Section title="Committee / cell overview">
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Members">
        <MemberCards
          rows={members}
          emptyDescription="No committee or cell members have been published yet."
        />
      </Section>
      <Section title="Orders, minutes and reports">
        <DocumentCards
          rows={documents}
          emptyDescription="No public orders, meeting minutes, or reports are linked yet."
        />
      </Section>
      <Section title="Additional committee details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "body",
            "members",
            "committee",
            "people",
            "documents",
            "orders",
            "minutes",
            "reports",
          ]}
        />
      </Section>
    </div>
  );
}

function fileRowsFrom(value: unknown, fallbackTitle: string): JsonRecord[] {
  if (Array.isArray(value)) return asRows(value);
  const record = asRecord(value);
  if (Object.keys(record).length)
    return [
      {
        title:
          textLike(record, [
            "title",
            "name",
            "label",
            "filename",
            "original_filename",
          ]) || fallbackTitle,
        ...record,
      },
    ];
  const href = safeHref(value);
  if (href) return [{ title: fallbackTitle, url: href }];
  return [];
}

function DateCards({
  rows,
  emptyDescription,
}: {
  rows: JsonRecord[];
  emptyDescription: string;
}) {
  if (!rows.length)
    return (
      <EmptyState
        title="No dates published yet"
        description={emptyDescription}
      />
    );
  return (
    <div className="grid gap-4 md:grid-cols-2">
      {rows.map((row, index) => {
        const title =
          textLike(row, [
            "title",
            "event",
            "activity",
            "name",
            "label",
            "value",
          ]) || `Date ${index + 1}`;
        const date = textLike(row, ["date", "start_date", "from", "period"]);
        const endDate = textLike(row, ["end_date", "to"]);
        const entries = nonEmptyEntries(row, [
          "title",
          "event",
          "activity",
          "name",
          "label",
          "value",
          "date",
          "start_date",
          "from",
          "period",
          "end_date",
          "to",
        ]);
        return (
          <article
            key={`${title}-${index}`}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
          >
            <p className="text-xs font-semibold uppercase tracking-wide text-blue-800">
              {date}
              {endDate ? ` to ${endDate}` : ""}
            </p>
            <h3 className="mt-1 text-base font-bold text-slate-950">{title}</h3>
            {entries.length ? (
              <div className="mt-3 grid gap-2 text-sm text-slate-700">
                {entries.map(([key, value]) => (
                  <p key={key}>
                    <span className="font-semibold">{labelFromKey(key)}:</span>{" "}
                    {valueAsText(value)}
                  </p>
                ))}
              </div>
            ) : null}
          </article>
        );
      })}
    </div>
  );
}

function AboutInstitutionPage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  return (
    <div className="grid gap-6">
      <Section
        title="Institution profile"
        subtitle="Official public introduction for visitors, students, parents, and stakeholders."
      >
        <div className="grid gap-4 md:grid-cols-3">
          <DetailItem
            label="Established year"
            value={content.established_year}
          />
          <DetailItem
            label="Recognition / approval"
            value={content.recognition}
          />
          <DetailItem label="Page status" value={detail.page.status} />
        </div>
        {overview ? (
          <p className="mt-6 whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="The public profile summary has not been published yet."
          />
        )}
      </Section>
      <Section title="Vision and mission">
        <div className="grid gap-4 md:grid-cols-2">
          {asString(content.vision) ? (
            <DetailItem label="Vision" value={content.vision} />
          ) : (
            <EmptyState
              title="Vision not published yet"
              description="This information has not been published yet."
            />
          )}
          {asString(content.mission) ? (
            <DetailItem label="Mission" value={content.mission} />
          ) : (
            <EmptyState
              title="Mission not published yet"
              description="This information has not been published yet."
            />
          )}
        </div>
      </Section>
      <Section title="Additional profile details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "established_year",
            "vision",
            "mission",
            "recognition",
          ]}
        />
      </Section>
    </div>
  );
}

function ProgramPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const outcomes = asRows(content.programme_outcomes || content.outcomes);
  const syllabus = fileRowsFrom(
    content.scheme_or_syllabus || content.syllabus || content.documents,
    "Scheme / syllabus document",
  );
  return (
    <div className="grid gap-6">
      <Section
        title="Programme snapshot"
        subtitle="Academic programme information for prospective and enrolled students."
      >
        <div className="grid gap-4 md:grid-cols-4">
          <DetailItem label="Level" value={content.level} />
          <DetailItem label="Duration" value={content.duration} />
          <DetailItem label="Intake" value={content.intake} />
          <DetailItem
            label="Department"
            value={content.department || content.department_name}
          />
        </div>
      </Section>
      <Section title="Eligibility">
        <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
          {asString(content.eligibility) ||
            "Eligibility details have not been published yet."}
        </p>
      </Section>
      <Section title="Programme outcomes">
        <RepeaterCards rows={outcomes} />
        {!outcomes.length ? (
          <EmptyState
            title="Outcomes not published yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Scheme and syllabus">
        <DocumentCards
          rows={syllabus}
          emptyDescription="No public scheme or syllabus document is linked yet."
        />
      </Section>
      <Section title="Additional programme details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "level",
            "duration",
            "intake",
            "department",
            "department_name",
            "eligibility",
            "programme_outcomes",
            "outcomes",
            "scheme_or_syllabus",
            "syllabus",
            "documents",
          ]}
        />
      </Section>
    </div>
  );
}

function AcademicCalendarPage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const files = fileRowsFrom(
    content.calendar_file || content.documents,
    "Academic calendar file",
  );
  const dates = asRows(
    content.important_dates || content.dates || content.events,
  );
  return (
    <div className="grid gap-6">
      <Section
        title="Academic calendar"
        subtitle="Key academic schedule information published by the institution."
      >
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="Academic year" value={content.academic_year} />
        </div>
      </Section>
      <Section title="Calendar file">
        <DocumentCards
          rows={files}
          emptyDescription="No public academic calendar file is linked yet."
        />
      </Section>
      <Section title="Important dates">
        <DateCards
          rows={dates}
          emptyDescription="Academic dates have not been published yet."
        />
      </Section>
      <Section title="Additional calendar details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "academic_year",
            "calendar_file",
            "documents",
            "important_dates",
            "dates",
            "events",
          ]}
        />
      </Section>
    </div>
  );
}

function SyllabusPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const documents = asRows(
    content.documents || content.syllabus_documents || content.syllabi,
  );
  return (
    <div className="grid gap-6">
      <Section title="Syllabus overview">
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Syllabus documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No public syllabus documents are linked yet."
        />
      </Section>
      <Section title="Additional syllabus details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "documents",
            "syllabus_documents",
            "syllabi",
          ]}
        />
      </Section>
    </div>
  );
}

function ExaminationPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview =
    asString(content.exam_overview || content.overview) ||
    detail.page.content_body;
  const timetable = fileRowsFrom(
    content.exam_timetable || content.timetable_file || content.documents,
    "Examination timetable",
  );
  const resultLinks = asRows(content.result_links || content.results);
  const forms = asRows(content.forms || content.exam_forms);
  return (
    <div className="grid gap-6">
      <Section title="Examination overview">
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Timetable">
        <DocumentCards
          rows={timetable}
          emptyDescription="No public examination timetable is linked yet."
        />
      </Section>
      <Section title="Result links">
        <LinkCards
          rows={resultLinks}
          emptyDescription="No public result links have been published yet."
        />
      </Section>
      <Section title="Forms and downloads">
        <DocumentCards
          rows={forms}
          emptyDescription="No examination forms or downloads are linked yet."
        />
      </Section>
      <Section title="Additional examination details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "exam_overview",
            "overview",
            "exam_timetable",
            "timetable_file",
            "documents",
            "result_links",
            "results",
            "forms",
            "exam_forms",
          ]}
        />
      </Section>
    </div>
  );
}

function AdmissionPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const admissionLink = safeHref(content.admission_link || content.apply_url || content.portal_url);
  const prospectus = fileRowsFrom(
    content.prospectus || content.brochure || content.prospectus_file,
    "Prospectus / brochure",
  );
  const fee = fileRowsFrom(
    content.fee_structure || content.fee_file,
    "Fee structure document",
  );
  const dates = asRows(content.important_dates || content.dates);
  const links = asRows(
    content.links || content.notice_links || content.help_links,
  );
  const contact = {
    contact_person: content.contact_person,
    contact_email: content.contact_email,
    contact_phone: content.contact_phone,
    office_hours: content.office_hours,
  };
  return (
    <div className="grid gap-6">
      <Section
        title="Admissions information"
        subtitle="Public admission information only. Application submission, merit list, verification, payment and full admission ERP workflows are not part of this page."
      >
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="Session" value={content.session} />
          <DetailItem label="Office hours" value={content.office_hours} />
        </div>
        {overview ? (
          <p className="mt-5 whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : null}
        {admissionLink ? (
          <a
            href={admissionLink}
            target={admissionLink.startsWith("http") ? "_blank" : undefined}
            rel="noreferrer"
            className="mt-5 inline-flex rounded-xl bg-blue-700 px-5 py-3 text-sm font-bold text-white hover:bg-blue-800"
          >
            Open admission link
          </a>
        ) : null}
      </Section>
      <Section title="Important dates">
        <DateCards
          rows={dates}
          emptyDescription="Admission dates have not been published yet."
        />
      </Section>
      <Section title="Prospectus / brochure">
        <DocumentCards
          rows={prospectus}
          emptyDescription="No public prospectus or brochure document is linked yet."
        />
      </Section>
      <Section title="Fee structure">
        <DocumentCards
          rows={fee}
          emptyDescription="No public fee structure document is linked yet."
        />
      </Section>
      <Section title="Eligibility and guidance">
        {asString(content.eligibility || content.process) ? (
          <div className="grid gap-5 text-base leading-8 text-slate-700">
            {asString(content.eligibility) ? (
              <div>
                <h3 className="text-lg font-bold text-slate-950">Eligibility / instructions</h3>
                <p className="mt-2 whitespace-pre-wrap">{asString(content.eligibility)}</p>
              </div>
            ) : null}
            {asString(content.process) ? (
              <div>
                <h3 className="text-lg font-bold text-slate-950">How to apply / guidance</h3>
                <p className="mt-2 whitespace-pre-wrap">{asString(content.process)}</p>
              </div>
            ) : null}
          </div>
        ) : (
          <EmptyState
            title="Guidance not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Admission notices and help links">
        <LinkCards
          rows={links}
          emptyDescription="No admission notice, brochure, or help links have been published yet."
        />
      </Section>
      <Section title="Admission contact">
        <RecordGrid record={contact} />
      </Section>
      <Section title="Additional admission information">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "session",
            "overview",
            "admission_link",
            "apply_url",
            "portal_url",
            "eligibility",
            "process",
            "prospectus",
            "brochure",
            "prospectus_file",
            "fee_structure",
            "fee_file",
            "important_dates",
            "dates",
            "links",
            "notice_links",
            "help_links",
            "contact_person",
            "contact_email",
            "contact_phone",
            "office_hours",
          ]}
        />
      </Section>
    </div>
  );
}

function StudentServicePage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const services = asRows(content.services || content.facilities);
  const links = asRows(content.links || content.useful_links);
  return (
    <div className="grid gap-6">
      <Section title="Student service overview">
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Services">
        <RepeaterCards rows={services} />
        {!services.length ? (
          <EmptyState
            title="No services listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Useful links">
        <LinkCards
          rows={links}
          emptyDescription="No student-service links have been published yet."
        />
      </Section>
      <Section title="Additional service details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "services",
            "facilities",
            "links",
            "useful_links",
          ]}
        />
      </Section>
    </div>
  );
}

function LibraryPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const resources = asRows(
    content.resources || content.services || content.links,
  );
  return (
    <div className="grid gap-6">
      <Section title="Library overview">
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Timings">
        <DetailItem
          label="Office hours"
          value={content.office_hours || content.timings}
        />
      </Section>
      <Section title="Resources">
        <RepeaterCards rows={resources} />
        {!resources.length ? (
          <EmptyState
            title="No resources listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Additional library details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "office_hours",
            "timings",
            "resources",
            "services",
            "links",
          ]}
        />
      </Section>
    </div>
  );
}

function CentralFacilityPage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const facilities = asRows(
    content.facilities || content.equipment || content.services,
  );
  return (
    <div className="grid gap-6">
      <Section title="Facility overview">
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Facility details">
        <RepeaterCards rows={facilities} />
        {!facilities.length ? (
          <EmptyState
            title="No facility details listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Contact">
        <DetailItem
          label="Contact person"
          value={content.contact_person || content.contact}
        />
      </Section>
      <Section title="Additional facility details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "facilities",
            "equipment",
            "services",
            "contact_person",
            "contact",
          ]}
        />
      </Section>
    </div>
  );
}

function ResearchPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const areas = asRows(content.research_areas || content.areas);
  const projects = asRows(content.projects || content.research_projects);
  const publications = asRows(content.publications || content.papers);
  const patents = asRows(content.patents || content.ipr);
  return (
    <div className="grid gap-6">
      <Section title="Research areas">
        <RepeaterCards rows={areas} />
        {!areas.length ? (
          <EmptyState
            title="No research areas listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Projects">
        <RepeaterCards rows={projects} />
        {!projects.length ? (
          <EmptyState
            title="No projects listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Publications">
        <RepeaterCards rows={publications} />
        {!publications.length ? (
          <EmptyState
            title="No publications listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Patents / IPR">
        <RepeaterCards rows={patents} />
        {!patents.length ? (
          <EmptyState
            title="No patents listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Additional research details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "research_areas",
            "areas",
            "projects",
            "research_projects",
            "publications",
            "papers",
            "patents",
            "ipr",
          ]}
        />
      </Section>
    </div>
  );
}


function ContactPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const address = asString(content.address) || detail.page.content_body;
  const phone = asString(content.phone || content.mobile || content.telephone);
  const email = asString(content.email);
  const officeHours = asString(content.office_hours || content.timings);
  const mapLink = safeHref(content.map_link || content.map_url || content.location_url);
  const offices = asRows(content.offices || content.contacts || content.departments);
  const helplines = asRows(content.helplines || content.helpdesk || content.emergency_contacts);

  return (
    <div className="grid gap-6">
      <Section
        title="Contact information"
        subtitle="Official contact details published by the institution."
      >
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="Phone" value={phone} />
          <DetailItem label="Email" value={email} />
          <DetailItem label="Office hours" value={officeHours} />
          <DetailItem label="Address" value={address} />
        </div>
        {mapLink ? (
          <a
            href={mapLink}
            target={mapLink.startsWith("http") ? "_blank" : undefined}
            rel="noreferrer"
            className="mt-5 inline-flex rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
          >
            Open map
          </a>
        ) : null}
      </Section>

      <Section title="Offices and contact points">
        <RepeaterCards rows={offices} />
        {!offices.length ? (
          <EmptyState
            title="No office contacts listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>

      <Section title="Helplines">
        <RepeaterCards rows={helplines} />
        {!helplines.length ? (
          <EmptyState
            title="No helplines listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>

      <Section title="Additional contact details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "address",
            "phone",
            "mobile",
            "telephone",
            "email",
            "office_hours",
            "timings",
            "map_link",
            "map_url",
            "location_url",
            "offices",
            "contacts",
            "departments",
            "helplines",
            "helpdesk",
            "emergency_contacts",
          ]}
        />
      </Section>
    </div>
  );
}

function DownloadPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const documents = asRows(content.documents || content.downloads || content.files);
  const categories = asRows(content.categories || content.sections);
  return (
    <div className="grid gap-6">
      <Section
        title="Downloads"
        subtitle="Public forms, circulars, handbooks, policies, ordinances, and other documents."
      >
        <DocumentCards
          rows={documents}
          emptyDescription="No public download documents have been linked yet."
        />
      </Section>
      {categories.length ? (
        <Section title="Download categories">
          <RepeaterCards rows={categories} />
        </Section>
      ) : null}
      <Section title="Additional download details">
        <RecordGrid
          record={content}
          hiddenKeys={["documents", "downloads", "files", "categories", "sections"]}
        />
      </Section>
    </div>
  );
}

function NoticeBoardPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const categories = asRows(content.categories || content.notice_categories);
  const notices = asRows(content.notices || content.public_notices || content.circulars);
  return (
    <div className="grid gap-6">
      <Section
        title="Notice board categories"
        subtitle="Categories help visitors find circulars, examination notices, tenders, recruitment notices, and general announcements."
      >
        <RepeaterCards rows={categories} />
        {!categories.length ? (
          <EmptyState
            title="No notice categories listed yet"
            description="Notice categories have not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Featured notices">
        <RepeaterCards rows={notices} />
        {!notices.length ? (
          <EmptyState
            title="No featured notices published yet"
            description="Published notices are also available through the main public notice-board route."
          />
        ) : null}
      </Section>
      <Section title="Additional notice-board details">
        <RecordGrid
          record={content}
          hiddenKeys={["categories", "notice_categories", "notices", "public_notices", "circulars"]}
        />
      </Section>
    </div>
  );
}

function EventPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const galleryItems = asRows(content.gallery_items || content.images || content.photos);
  const schedule = asRows(content.schedule || content.sessions || content.programme);
  const documents = asRows(content.documents || content.brochures || content.attachments);
  return (
    <div className="grid gap-6">
      <Section title="Event details">
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="Event date" value={content.event_date || content.date} />
          <DetailItem label="Venue" value={content.venue || content.location} />
        </div>
        {overview ? (
          <p className="mt-6 whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <div className="mt-6">
            <EmptyState
              title="Event overview not published yet"
              description="This information has not been published yet."
            />
          </div>
        )}
      </Section>
      <Section title="Programme schedule">
        <RepeaterCards rows={schedule} />
        {!schedule.length ? (
          <EmptyState
            title="No schedule listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Gallery">
        <GalleryCards rows={galleryItems} />
      </Section>
      <Section title="Event documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No brochure, invitation, report, or event attachment has been linked yet."
        />
      </Section>
      <Section title="Additional event details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "event_date",
            "date",
            "venue",
            "location",
            "overview",
            "gallery_items",
            "images",
            "photos",
            "schedule",
            "sessions",
            "programme",
            "documents",
            "brochures",
            "attachments",
          ]}
        />
      </Section>
    </div>
  );
}

function GalleryCards({ rows }: { rows: JsonRecord[] }) {
  if (!rows.length) {
    return (
      <EmptyState
        title="No gallery items published yet"
        description="This information has not been published yet."
      />
    );
  }
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
      {rows.map((row, index) => {
        const title = textLike(row, ["title", "caption", "name", "label", "value"]) || `Gallery item ${index + 1}`;
        const image = mediaUrl(row.image || row.photo || row.thumbnail || row.url || row.file_url);
        const link = safeHref(row.link || row.href || row.video_url || row.url);
        const entries = nonEmptyEntries(row, [
          "title",
          "caption",
          "name",
          "label",
          "value",
          "image",
          "photo",
          "thumbnail",
          "url",
          "file_url",
          "link",
          "href",
          "video_url",
        ]);
        return (
          <article
            key={`${title}-${index}`}
            className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm"
          >
            {image ? (
              <PublicOptimizedImage
                src={image}
                alt={title}
                className="h-48 w-full object-cover"
                width={640}
                height={320}
                sizes={PUBLIC_IMAGE_SIZE_HINTS.galleryCard}
              />
            ) : (
              <div className="flex h-48 items-center justify-center bg-slate-100 text-sm font-semibold text-slate-500">
                Media preview not linked
              </div>
            )}
            <div className="p-5">
              <h3 className="text-base font-bold text-slate-950">{title}</h3>
              {entries.length ? (
                <div className="mt-3 grid gap-2 text-sm text-slate-700">
                  {entries.map(([key, value]) => (
                    <p key={key}>
                      <span className="font-semibold">{labelFromKey(key)}:</span>{" "}
                      {valueAsText(value)}
                    </p>
                  ))}
                </div>
              ) : null}
              {link ? (
                <a
                  href={link}
                  target={link.startsWith("http") ? "_blank" : undefined}
                  rel="noreferrer"
                  className="mt-4 inline-flex rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Open media
                </a>
              ) : null}
            </div>
          </article>
        );
      })}
    </div>
  );
}

function GalleryPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const galleryItems = asRows(content.gallery_items || content.images || content.photos || content.albums);
  return (
    <div className="grid gap-6">
      <Section
        title="Gallery"
        subtitle="Public image, album, and media highlights."
      >
        <GalleryCards rows={galleryItems} />
      </Section>
      <Section title="Additional gallery details">
        <RecordGrid
          record={content}
          hiddenKeys={["gallery_items", "images", "photos", "albums"]}
        />
      </Section>
    </div>
  );
}

function FaqPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const questions = asRows(content.questions || content.faqs || content.items);
  return (
    <div className="grid gap-6">
      <Section
        title="Frequently asked questions"
        subtitle="Common questions and official answers for visitors."
      >
        {questions.length ? (
          <div className="grid gap-4">
            {questions.map((row, index) => {
              const question = textLike(row, ["question", "title", "q", "name", "value"]) || `Question ${index + 1}`;
              const answer = textLike(row, ["answer", "response", "a", "description", "body"]);
              const entries = nonEmptyEntries(row, ["question", "title", "q", "name", "value", "answer", "response", "a", "description", "body"]);
              return (
                <article
                  key={`${question}-${index}`}
                  className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                >
                  <h3 className="text-base font-bold text-slate-950">{question}</h3>
                  {answer ? (
                    <p className="mt-3 whitespace-pre-wrap text-sm leading-7 text-slate-700">
                      {answer}
                    </p>
                  ) : (
                    <p className="mt-3 text-sm text-slate-500">Answer not published yet.</p>
                  )}
                  {entries.length ? (
                    <div className="mt-4 grid gap-2 text-sm text-slate-700">
                      {entries.map(([key, value]) => (
                        <p key={key}>
                          <span className="font-semibold">{labelFromKey(key)}:</span>{" "}
                          {valueAsText(value)}
                        </p>
                      ))}
                    </div>
                  ) : null}
                </article>
              );
            })}
          </div>
        ) : (
          <EmptyState
            title="No FAQs published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Additional FAQ details">
        <RecordGrid record={content} hiddenKeys={["questions", "faqs", "items"]} />
      </Section>
    </div>
  );
}

function OrganogramPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview) || detail.page.content_body;
  const chart = asRows(content.chart || content.organogram || content.hierarchy);
  return (
    <div className="grid gap-6">
      <Section title="Organogram overview">
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Overview not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Hierarchy">
        {chart.length ? (
          <div className="grid gap-4">
            {chart.map((row, index) => {
              const title = textLike(row, ["title", "post", "designation", "name", "value"]) || `Position ${index + 1}`;
              const parent = textLike(row, ["reports_to", "parent", "under"]);
              const entries = nonEmptyEntries(row, ["title", "post", "designation", "name", "value", "reports_to", "parent", "under"]);
              return (
                <article
                  key={`${title}-${index}`}
                  className="rounded-2xl border border-slate-200 bg-slate-50 p-5"
                >
                  <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">
                    <h3 className="text-base font-bold text-slate-950">{title}</h3>
                    {parent ? <Chip>Reports to: {parent}</Chip> : null}
                  </div>
                  {entries.length ? (
                    <div className="mt-3 grid gap-2 text-sm text-slate-700 md:grid-cols-2">
                      {entries.map(([key, value]) => (
                        <p key={key}>
                          <span className="font-semibold">{labelFromKey(key)}:</span>{" "}
                          {valueAsText(value)}
                        </p>
                      ))}
                    </div>
                  ) : null}
                </article>
              );
            })}
          </div>
        ) : (
          <EmptyState
            title="No hierarchy items published yet"
            description="Organogram rows have not been published yet."
          />
        )}
      </Section>
      <Section title="Additional organogram details">
        <RecordGrid record={content} hiddenKeys={["overview", "chart", "organogram", "hierarchy"]} />
      </Section>
    </div>
  );
}

function PolicyPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const body = asString(content.body || content.overview || content.summary) || detail.page.content_body;
  const policyDocument = asRecord(content.policy_document);
  const documents = [policyDocument, ...asRows(content.documents || content.attachments)].filter((row) => Object.keys(row).length > 0);
  return (
    <div className="grid gap-6">
      <Section title="Policy summary">
        {body ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {body}
          </p>
        ) : (
          <EmptyState
            title="Policy summary not published yet"
            description="This information has not been published yet."
          />
        )}
      </Section>
      <Section title="Policy documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No public policy document has been linked yet."
        />
      </Section>
      <Section title="Policy metadata">
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="Effective date" value={content.effective_date} />
          <DetailItem label="Last reviewed" value={content.last_reviewed || content.review_date} />
          <DetailItem label="Responsible office" value={content.owner || content.responsible_office} />
          <DetailItem label="Next review" value={content.next_review_date} />
        </div>
      </Section>
      <Section title="Additional policy details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "body",
            "overview",
            "summary",
            "policy_document",
            "documents",
            "attachments",
            "effective_date",
            "last_reviewed",
            "review_date",
            "owner",
            "responsible_office",
            "next_review_date",
          ]}
        />
      </Section>
    </div>
  );
}

function OrdinancePage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const documents = asRows(content.documents || content.ordinances || content.statutes || content.rules);
  return (
    <div className="grid gap-6">
      <Section
        title="Ordinances, statutes and regulations"
        subtitle="Published statutory rules, ordinances, acts, codes, and regulations."
      >
        <DocumentCards
          rows={documents}
          emptyDescription="No public ordinance, statute, or regulation document has been linked yet."
        />
      </Section>
      <Section title="Additional ordinance details">
        <RecordGrid
          record={content}
          hiddenKeys={["documents", "ordinances", "statutes", "rules"]}
        />
      </Section>
    </div>
  );
}

function TimetablePage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const documents = asRows(content.documents || content.timetable_documents || content.files);
  const schedules = asRows(content.schedule || content.timetables || content.entries);
  return (
    <div className="grid gap-6">
      <Section title="Timetable summary">
        <div className="grid gap-4 md:grid-cols-2">
          <DetailItem label="Session" value={content.session || content.academic_year} />
          <DetailItem label="Programme / class" value={content.programme || content.class_name} />
        </div>
      </Section>
      <Section title="Timetable documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No public timetable documents are linked yet."
        />
      </Section>
      <Section title="Schedule entries">
        <RepeaterCards rows={schedules} />
        {!schedules.length ? (
          <EmptyState
            title="No schedule entries published yet"
            description="No tabular public schedule has been published yet."
          />
        ) : null}
      </Section>
      <Section title="Additional timetable details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "session",
            "academic_year",
            "programme",
            "class_name",
            "documents",
            "timetable_documents",
            "files",
            "schedule",
            "timetables",
            "entries",
          ]}
        />
      </Section>
    </div>
  );
}


function AlumniPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview || content.body || detail.page.content_body);
  const links = asRows(content.links || content.alumni_links || content.registration_links);
  const events = asRows(content.events || content.alumni_events);
  const achievements = asRows(content.achievements || content.alumni_achievements);
  const documents = asRows(content.documents || content.files);
  return (
    <div className="grid gap-6">
      <Section
        title="Alumni association"
        subtitle="Public information for alumni registration, engagement, achievements, and institutional alumni activity."
      >
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Alumni overview not published yet"
            description="This information has not been published yet."
          />
        )}
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <DetailItem label="Association / cell" value={content.association_name || content.cell_name} />
          <DetailItem label="Coordinator" value={content.coordinator || content.contact_person} />
          <DetailItem label="Email" value={content.email || content.contact_email} />
          <DetailItem label="Phone" value={content.phone || content.mobile || content.contact_phone} />
        </div>
      </Section>
      <Section title="Alumni links" subtitle="Registration forms, association portals, and external alumni resources.">
        <LinkCards
          rows={links}
          emptyDescription="No public alumni registration or association links have been published yet."
        />
      </Section>
      <Section title="Events and activities">
        <RepeaterCards rows={events} />
        {!events.length ? (
          <EmptyState
            title="No alumni events listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Achievements and contributions">
        <RepeaterCards rows={achievements} />
        {!achievements.length ? (
          <EmptyState
            title="No alumni achievements listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Alumni documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No public alumni documents have been linked yet."
        />
      </Section>
      <Section title="Additional alumni details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "body",
            "links",
            "alumni_links",
            "registration_links",
            "events",
            "alumni_events",
            "achievements",
            "alumni_achievements",
            "documents",
            "files",
            "association_name",
            "cell_name",
            "coordinator",
            "contact_person",
            "email",
            "contact_email",
            "phone",
            "mobile",
            "contact_phone",
          ]}
        />
      </Section>
    </div>
  );
}

function MouCollaborationPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview || detail.page.content_body);
  const mous = asRows(content.mous || content.collaborations || content.partners);
  const documents = asRows(content.documents || content.files);
  const links = asRows(content.links || content.external_links);
  return (
    <div className="grid gap-6">
      <Section
        title="MoUs and collaborations"
        subtitle="Institutional partnerships, industry linkages, academic collaborations, and signed memoranda."
      >
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Collaboration overview not published yet"
            description="A collaboration summary has not been published yet."
          />
        )}
      </Section>
      <Section title="Collaboration records">
        <RepeaterCards rows={mous} />
        {!mous.length ? (
          <EmptyState
            title="No collaboration records listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Supporting documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No public MoU or collaboration documents have been linked yet."
        />
      </Section>
      <Section title="Related links">
        <LinkCards
          rows={links}
          emptyDescription="No public collaboration links have been published yet."
        />
      </Section>
      <Section title="Additional collaboration details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "mous",
            "collaborations",
            "partners",
            "documents",
            "files",
            "links",
            "external_links",
          ]}
        />
      </Section>
    </div>
  );
}

function RecruitmentPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview || content.body || detail.page.content_body);
  const notices = asRows(content.notices || content.recruitment_notices || content.vacancies || content.jobs);
  const documents = asRows(content.documents || content.files);
  const links = asRows(content.links || content.application_links);
  return (
    <div className="grid gap-6">
      <Section
        title="Recruitment"
        subtitle="Recruitment notices, vacancies, interview schedules, results, and application information."
      >
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Recruitment overview not published yet"
            description="This information has not been published yet."
          />
        )}
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <DetailItem label="Recruitment contact" value={content.contact_person || content.nodal_officer} />
          <DetailItem label="Email" value={content.email || content.contact_email} />
          <DetailItem label="Phone" value={content.phone || content.contact_phone} />
          <DetailItem label="Last updated" value={content.last_updated || content.updated_on} />
        </div>
      </Section>
      <Section title="Recruitment notices and vacancies">
        <RepeaterCards rows={notices} />
        {!notices.length ? (
          <EmptyState
            title="No recruitment notices listed yet"
            description="No recruitment vacancy, eligibility, important date, result, or interview schedule rows have been published yet."
          />
        ) : null}
      </Section>
      <Section title="Recruitment documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No public recruitment documents have been linked yet."
        />
      </Section>
      <Section title="Application links">
        <LinkCards
          rows={links}
          emptyDescription="No recruitment application or result links have been published yet."
        />
      </Section>
      <Section title="Additional recruitment details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "body",
            "notices",
            "recruitment_notices",
            "vacancies",
            "jobs",
            "documents",
            "files",
            "links",
            "application_links",
            "contact_person",
            "nodal_officer",
            "email",
            "contact_email",
            "phone",
            "contact_phone",
            "last_updated",
            "updated_on",
          ]}
        />
      </Section>
    </div>
  );
}

function ScholarshipPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview || content.body || detail.page.content_body);
  const schemes = asRows(content.schemes || content.scholarships || content.fellowships);
  const documents = asRows(content.documents || content.files);
  const links = asRows(content.links || content.application_links || content.portal_links);
  return (
    <div className="grid gap-6">
      <Section
        title="Scholarships and financial support"
        subtitle="Scholarship, fellowship, freeship, and financial assistance information for students."
      >
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Scholarship overview not published yet"
            description="This information has not been published yet."
          />
        )}
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <DetailItem label="Responsible office" value={content.office || content.section || content.department} />
          <DetailItem label="Nodal officer" value={content.nodal_officer || content.contact_person} />
          <DetailItem label="Email" value={content.email || content.contact_email} />
          <DetailItem label="Phone" value={content.phone || content.contact_phone} />
        </div>
      </Section>
      <Section title="Available schemes">
        <RepeaterCards rows={schemes} />
        {!schemes.length ? (
          <EmptyState
            title="No scholarship schemes listed yet"
            description="This information has not been published yet."
          />
        ) : null}
      </Section>
      <Section title="Documents and guidelines">
        <DocumentCards
          rows={documents}
          emptyDescription="No public scholarship documents or guidelines have been linked yet."
        />
      </Section>
      <Section title="Application and portal links">
        <LinkCards
          rows={links}
          emptyDescription="No public scholarship application links have been published yet."
        />
      </Section>
      <Section title="Additional scholarship details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "body",
            "schemes",
            "scholarships",
            "fellowships",
            "documents",
            "files",
            "links",
            "application_links",
            "portal_links",
            "office",
            "section",
            "department",
            "nodal_officer",
            "contact_person",
            "email",
            "contact_email",
            "phone",
            "contact_phone",
          ]}
        />
      </Section>
    </div>
  );
}

function TenderPage({ detail }: { detail: PublicStructuredPageDetail }) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(content.overview || content.body || detail.page.content_body);
  const documents = asRows(content.documents || content.tender_documents || content.files);
  const tenders = asRows(content.tenders || content.procurements || content.notices);
  const links = asRows(content.links || content.eprocurement_links || content.portal_links);
  return (
    <div className="grid gap-6">
      <Section
        title="Tenders and procurement"
        subtitle="Tender notices, quotations, corrigenda, procurement updates, and award information."
      >
        {overview ? (
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        ) : (
          <EmptyState
            title="Tender overview not published yet"
            description="Tender instructions, submission method, and office contact information have not been published yet."
          />
        )}
        <div className="mt-5 grid gap-4 md:grid-cols-2">
          <DetailItem label="Procurement office" value={content.office || content.department || content.section} />
          <DetailItem label="Contact person" value={content.contact_person || content.nodal_officer} />
          <DetailItem label="Email" value={content.email || content.contact_email} />
          <DetailItem label="Phone" value={content.phone || content.contact_phone} />
        </div>
      </Section>
      <Section title="Tender notices and procurement rows">
        <RepeaterCards rows={tenders} />
        {!tenders.length ? (
          <EmptyState
            title="No tender rows listed yet"
            description="No tender rows have been published yet."
          />
        ) : null}
      </Section>
      <Section title="Tender documents">
        <DocumentCards
          rows={documents}
          emptyDescription="No public tender documents have been linked yet."
        />
      </Section>
      <Section title="Procurement links">
        <LinkCards
          rows={links}
          emptyDescription="No public procurement portal or tender links have been published yet."
        />
      </Section>
      <Section title="Additional tender details">
        <RecordGrid
          record={content}
          hiddenKeys={[
            "overview",
            "body",
            "documents",
            "tender_documents",
            "files",
            "tenders",
            "procurements",
            "notices",
            "links",
            "eprocurement_links",
            "portal_links",
            "office",
            "department",
            "section",
            "contact_person",
            "nodal_officer",
            "email",
            "contact_email",
            "phone",
            "contact_phone",
          ]}
        />
      </Section>
    </div>
  );
}

function GenericAcademicPage({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  const content = asRecord(detail.page.structured_content);
  const overview = asString(
    content.overview ||
      content.body ||
      content.disclosure_body ||
      detail.page.content_body,
  );
  const remainingBlocks = detail.rendered_blocks.filter(
    (block) =>
      !["overview", "body", "disclosure_body"].includes(block.field_key),
  );
  if (!overview && !remainingBlocks.length) {
    return (
      <EmptyState
        title="Page content is not published yet"
        description="This public page is available, but detailed content has not been published yet."
      />
    );
  }

  return (
    <div className="grid gap-6">
      {overview ? (
        <Section title="Overview">
          <p className="whitespace-pre-wrap text-base leading-8 text-slate-700">
            {overview}
          </p>
        </Section>
      ) : null}
      {remainingBlocks.map((block) => (
        <RenderedBlock key={block.field_key} block={block} />
      ))}
    </div>
  );
}

function RenderedBlock({ block }: { block: Block }) {
  const url = mediaUrl(block.value);
  if ((block.field_type === "image" || block.field_type === "file") && url) {
    const record = asRecord(block.value);
    const label = asString(record.label || record.filename) || block.label;
    return (
      <Section title={block.label}>
        {block.field_type === "image" ? (
          <PublicOptimizedImage
            src={url}
            alt={label}
            className="max-h-96 w-full rounded-2xl object-cover ring-1 ring-slate-200"
            width={960}
            height={540}
            sizes="(min-width: 1024px) 768px, 100vw"
          />
        ) : (
          <a
            href={publicAssetUrl(url)}
            className="inline-flex rounded-xl bg-blue-700 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-800"
            target="_blank"
            rel="noreferrer"
          >
            Open {label}
          </a>
        )}
      </Section>
    );
  }
  const rows = asRows(block.value);
  if (block.field_type === "repeater" && rows.length) {
    return (
      <Section title={block.label}>
        <RepeaterCards rows={rows} />
      </Section>
    );
  }
  const record = asRecord(block.value);
  if (Object.keys(record).length) {
    return (
      <Section title={block.label}>
        <RecordGrid record={record} />
      </Section>
    );
  }
  return (
    <Section title={block.label}>
      <p className="whitespace-pre-wrap text-sm leading-7 text-slate-800">
        {valueAsText(block.value)}
      </p>
    </Section>
  );
}

export function AcademicPageRenderer({
  detail,
}: {
  detail: PublicStructuredPageDetail;
}) {
  if (detail.page.page_type_key === "department_page")
    return <DepartmentPage detail={detail} />;
  if (detail.page.page_type_key === "faculty_profile")
    return <FacultyProfilePage detail={detail} />;
  if (detail.page.page_type_key === "staff_directory")
    return <StaffDirectoryPage detail={detail} />;
  if (detail.page.page_type_key === "authority_profile")
    return <AuthorityProfilePage detail={detail} />;
  if (detail.page.page_type_key === "ugc_public_self_disclosure")
    return <UgcPublicSelfDisclosurePage detail={detail} />;
  if (detail.page.page_type_key === "disclosure_page")
    return <DisclosurePage detail={detail} />;
  if (detail.page.page_type_key === "iqac_page")
    return <IqacPage detail={detail} />;
  if (detail.page.page_type_key === "naac_page")
    return <NaacPage detail={detail} />;
  if (detail.page.page_type_key === "nirf_page")
    return <NirfPage detail={detail} />;
  if (detail.page.page_type_key === "aishe_page")
    return <AishePage detail={detail} />;
  if (detail.page.page_type_key === "rti_page")
    return <RtiPage detail={detail} />;
  if (detail.page.page_type_key === "grievance_page")
    return <GrievancePage detail={detail} />;
  if (detail.page.page_type_key === "committee_page")
    return <CommitteePage detail={detail} />;
  if (detail.page.page_type_key === "about_institution")
    return <AboutInstitutionPage detail={detail} />;
  if (detail.page.page_type_key === "program_page")
    return <ProgramPage detail={detail} />;
  if (detail.page.page_type_key === "academic_calendar_page")
    return <AcademicCalendarPage detail={detail} />;
  if (detail.page.page_type_key === "syllabus_page")
    return <SyllabusPage detail={detail} />;
  if (detail.page.page_type_key === "examination_page")
    return <ExaminationPage detail={detail} />;
  if (detail.page.page_type_key === "admission_page")
    return <AdmissionPage detail={detail} />;
  if (detail.page.page_type_key === "student_service_page")
    return <StudentServicePage detail={detail} />;
  if (detail.page.page_type_key === "library_page")
    return <LibraryPage detail={detail} />;
  if (detail.page.page_type_key === "central_facility_page")
    return <CentralFacilityPage detail={detail} />;
  if (detail.page.page_type_key === "research_page")
    return <ResearchPage detail={detail} />;
  if (detail.page.page_type_key === "contact_page")
    return <ContactPage detail={detail} />;
  if (detail.page.page_type_key === "download_page")
    return <DownloadPage detail={detail} />;
  if (detail.page.page_type_key === "notice_board_page")
    return <NoticeBoardPage detail={detail} />;
  if (detail.page.page_type_key === "event_page")
    return <EventPage detail={detail} />;
  if (detail.page.page_type_key === "gallery_page")
    return <GalleryPage detail={detail} />;
  if (detail.page.page_type_key === "faq_page")
    return <FaqPage detail={detail} />;
  if (detail.page.page_type_key === "organogram_page")
    return <OrganogramPage detail={detail} />;
  if (detail.page.page_type_key === "policy_page")
    return <PolicyPage detail={detail} />;
  if (detail.page.page_type_key === "ordinance_page")
    return <OrdinancePage detail={detail} />;
  if (detail.page.page_type_key === "timetable_page")
    return <TimetablePage detail={detail} />;
  if (detail.page.page_type_key === "alumni_page")
    return <AlumniPage detail={detail} />;
  if (detail.page.page_type_key === "mou_collaboration_page")
    return <MouCollaborationPage detail={detail} />;
  if (detail.page.page_type_key === "recruitment_page")
    return <RecruitmentPage detail={detail} />;
  if (detail.page.page_type_key === "scholarship_page")
    return <ScholarshipPage detail={detail} />;
  if (detail.page.page_type_key === "tender_page")
    return <TenderPage detail={detail} />;
  return <GenericAcademicPage detail={detail} />;
}
