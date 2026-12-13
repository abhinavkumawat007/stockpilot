"use client";

import { Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Button } from "../button";
import { Alert } from "../feedback";
import "./interactive.css";

const csvTypes = [".csv", "text/csv"];
const number = new Intl.NumberFormat("en-US");

function matchesType(file: File, type: string) {
  const normalized = type.trim().toLowerCase();
  if (normalized.startsWith(".")) return file.name.toLowerCase().endsWith(normalized);
  if (normalized.endsWith("/*")) return file.type.toLowerCase().startsWith(normalized.slice(0, -1));
  return file.type.toLowerCase() === normalized;
}

export function FileUpload({ file, onChange, accept = csvTypes, maxBytes = 5_000_000 }: {
  file: File | null;
  onChange: (file: File | null) => void;
  accept?: readonly string[];
  maxBytes?: number;
}) {
  const input = useRef<HTMLInputElement>(null);
  const choose = useRef<HTMLButtonElement>(null);
  const [issue, setIssue] = useState<string>();
  const [dragging, setDragging] = useState(false);

  function select(files: FileList | null) {
    if (!files?.length) return;
    const candidate = files[0];
    if (files.length > 1) return setIssue("Choose one file at a time.");
    if (accept.length && !accept.some((type) => matchesType(candidate, type))) {
      return setIssue("Choose an accepted file type.");
    }
    if (candidate.size > maxBytes) return setIssue("The file exceeds the size limit.");
    setIssue(undefined);
    onChange(candidate);
  }

  return (
    <div className="file-control">
      <div className="file-drop" data-dragging={dragging || undefined}
        onDragOver={(event) => {
          if (!event.dataTransfer.types.includes("Files")) return;
          event.preventDefault();
          event.dataTransfer.dropEffect = "copy";
          setDragging(true);
        }}
        onDragLeave={(event) => {
          if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) setDragging(false);
        }}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          select(event.dataTransfer.files);
        }}>
        <Upload size={20} aria-hidden />
        <div className="file-instructions">
          <strong>Drop a file here</strong>
          <p className="interactive-note">{accept.length ? accept.join(", ") : "Any file type"} · Maximum {number.format(maxBytes)} bytes</p>
        </div>
        <Button ref={choose} variant="outline" onClick={() => input.current?.click()}>{file ? "Replace file" : "Choose file"}</Button>
        <input ref={input} type="file" hidden accept={accept.join(",")} aria-label="Select local file"
          onChange={(event) => { select(event.target.files); event.target.value = ""; }} />
      </div>
      {file && (
        <div className="file-details">
          <div role="status"><strong>{file.name}</strong><p className="interactive-note">
            {number.format(file.size)} bytes{file.type ? " · " + file.type : ""}
          </p></div>
          <Button variant="ghost" onClick={() => {
            choose.current?.focus();
            onChange(null);
            setIssue(undefined);
          }}>Remove file</Button>
        </div>
      )}
      {issue && <Alert tone="danger">{issue}</Alert>}
    </div>
  );
}
