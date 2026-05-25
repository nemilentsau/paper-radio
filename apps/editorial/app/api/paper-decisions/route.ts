import { invalidateEditorialIndexCache, jsonError, runPaperRadio } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { paper_id?: string; status?: string; notes?: string; tags?: string[] };
    const args = [
      "editorial-save-paper-decision",
      "--paper-id",
      body.paper_id ?? "",
      "--status",
      body.status ?? "",
      "--notes",
      body.notes ?? "",
      "--tags",
      (body.tags ?? []).join(","),
    ];
    const stdout = await runPaperRadio(args);
    invalidateEditorialIndexCache();
    return Response.json(JSON.parse(stdout));
  } catch (error) {
    return jsonError(error);
  }
}
