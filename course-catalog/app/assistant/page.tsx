import { verifySession } from "@/lib/dal";
import AssistantClient from "./AssistantClient";

export default async function AssistantPage() {
  await verifySession(); // redirect to /login if not authenticated
  return <AssistantClient />;
}
