import { redirect } from "next/navigation";

/** `/learn` is a convenience alias for the canonical `/learn-genomics`. */
export default function LearnAliasPage() {
  redirect("/learn-genomics");
}
