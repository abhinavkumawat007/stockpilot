import { ChevronDown } from "lucide-react";
import { useId, type ComponentProps, type ReactNode } from "react";

type FieldProps = {
  id?: string;
  label: string;
  labelAction?: ReactNode;
  description?: string;
  error?: string;
  "aria-describedby"?: string;
};

// Keep the native input or select as the form control, including its ref.
function Field({
  id, label, labelAction, description, error, "aria-describedby": describedBy, children,
}: FieldProps & { children: (attributes: {
  id: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
}) => ReactNode }) {
  const generatedId = useId();
  const controlId = id ?? generatedId;
  const descriptions = [
    describedBy, description && `${controlId}-hint`, error && `${controlId}-error`,
  ].filter(Boolean).join(" ");

  return (
    <div className="field">
      <div className="flex items-center justify-between gap-2">
        <label htmlFor={controlId}>{label}</label>
        {labelAction}
      </div>
      <div className="field-control">
        {children({
          id: controlId,
          "aria-describedby": descriptions || undefined,
          "aria-invalid": error ? true : undefined,
        })}
      </div>
      {description && <p id={`${controlId}-hint`}>{description}</p>}
      {error && <p id={`${controlId}-error`} role="alert">{error}</p>}
    </div>
  );
}

export function Input({
  id, label, labelAction, description, error, icon, endAction, className = "",
  "aria-describedby": describedBy, ...props
}: ComponentProps<"input"> & FieldProps & { icon?: ReactNode; endAction?: ReactNode }) {
  return (
    <Field {...{ id, label, labelAction, description, error }} aria-describedby={describedBy}>
      {(attributes) => (
        <>
          {icon && <span className="field-icon" aria-hidden>{icon}</span>}
          <input data-slot="input" className={`input ${className}`} {...attributes} {...props} />
          {endAction && <div className="field-action">{endAction}</div>}
        </>
      )}
    </Field>
  );
}

export function Select({
  id, label, labelAction, description, error, className = "",
  "aria-describedby": describedBy, ...props
}: Omit<ComponentProps<"select">, "multiple" | "size"> & FieldProps) {
  return (
    <Field {...{ id, label, labelAction, description, error }} aria-describedby={describedBy}>
      {(attributes) => (
        <>
          <select className={`input ${className}`} {...attributes} {...props} />
          <ChevronDown className="field-chevron" size={16} aria-hidden />
        </>
      )}
    </Field>
  );
}
