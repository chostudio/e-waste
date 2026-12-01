// Human names for part ids: the PartsList and the user's inventory name most of them.
import type { StatusDocument } from "./status";

export const prettyId = (id: string) => id.replace(/^inv_/, "").replace(/_/g, " ");

export function partNames(job: StatusDocument): Record<string, string> {
  const names: Record<string, string> = {};
  for (const part of job.artifacts.parts_list?.payload.parts ?? []) names[part.id] = part.name;
  for (const extra of job.artifacts.user_inventory?.payload.extras ?? []) names[extra.id] = extra.name;
  return names;
}

export const nameOf = (names: Record<string, string>, id: string) => names[id] ?? prettyId(id);
