import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";

export function SearchInput({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return <Input label="Search rows" type="search" placeholder="Search the table" icon={<Search size={16} />}
    value={value} onChange={(event) => onChange(event.target.value)} />;
}
