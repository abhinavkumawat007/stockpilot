import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";

export function SearchInput({ value, onChange, label = "Search rows" }: {
  value: string; onChange: (value: string) => void; label?: string;
}) {
  return <Input label={label} type="search" placeholder="Search the table" icon={<Search size={16} />}
    value={value} onChange={(event) => onChange(event.target.value)} />;
}
