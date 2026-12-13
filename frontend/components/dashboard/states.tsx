import type { ReactNode } from "react";
import { CircleAlert, PackageOpen } from "lucide-react";

type StateProps = {
  title?: string;
  description?: ReactNode;
  icon?: ReactNode;
  action?: ReactNode;
};

function State({ title, description, icon, action, error }: StateProps & { error?: boolean }) {
  return (
    <div className="dashboard-state" role={error ? "alert" : undefined}>
      <div className="state-icon" aria-hidden>{icon}</div>
      <h3>{title}</h3>
      {description != null && <div className="state-description">{description}</div>}
      {action && <div className="state-action">{action}</div>}
    </div>
  );
}

export function EmptyState({ title = "No data available", icon = <PackageOpen size={32} />, ...props }: StateProps) {
  return <State title={title} icon={icon} {...props} />;
}

export function ErrorState({ title = "Unable to load data", icon = <CircleAlert size={32} />, ...props }: StateProps) {
  return <State error title={title} icon={icon} {...props} />;
}
