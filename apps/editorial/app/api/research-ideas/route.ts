import { invalidateEditorialIndexCache, jsonError, runPaperRadio } from "@/lib/python";

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as {
      idea_id?: string;
      title?: string;
      status?: string;
      notes?: string;
      paper_ids?: string[];
      tags?: string[];
    };
    const args = [
      "editorial-save-research-idea",
      "--idea-id",
      body.idea_id ?? "",
      "--title",
      body.title ?? "",
      "--status",
      body.status ?? "",
      "--notes",
      body.notes ?? "",
      "--tags",
      (body.tags ?? []).join(","),
    ];
    for (const paperId of body.paper_ids ?? []) {
      args.push("--paper-id", paperId);
    }
    const stdout = await runPaperRadio(args);
    invalidateEditorialIndexCache();
    return Response.json(JSON.parse(stdout));
  } catch (error) {
    return jsonError(error);
  }
}
