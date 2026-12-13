import type { ReactNode } from "react";

type HeaderProps = {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
};

function Heading({ as: Tag, title, description, actions, className = "" }: HeaderProps & { as: "h1" | "h2" }) {
  return (
    <div className={`dashboard-heading ${className}`}>
      <div>
        <Tag>{title}</Tag>
        {description != null && <div className="heading-description">{description}</div>}
      </div>
      {actions && <div className="heading-actions">{actions}</div>}
    </div>
  );
}

export function PageHeader(props: HeaderProps) {
  return <Heading as="h1" {...props} />;
}

export function SectionHeader(props: HeaderProps) {
  return <Heading as="h2" {...props} />;
}
