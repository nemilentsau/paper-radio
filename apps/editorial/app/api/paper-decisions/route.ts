import { jsonError, runPaperRadioJson } from "@/lib/python";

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
    return Response.json(await runPaperRadioJson(args, { invalidateIndex: true }));
  } catch (error) {
    return jsonError(error);
  }
}
