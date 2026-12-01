import { redirect } from "next/navigation";

export default function NovosPage() {
  redirect("/imoveis?ordering=newest");
}
