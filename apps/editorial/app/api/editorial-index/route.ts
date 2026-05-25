import { getEditorialIndex, jsonError } from "@/lib/python";

export async function GET() {
  try {
    return Response.json(await getEditorialIndex());
  } catch (error) {
    return jsonError(error);
  }
}

