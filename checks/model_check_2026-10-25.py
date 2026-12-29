from openai import OpenAI
client = OpenAI()
print(client.models.retrieve("gpt-5.2-2025-12-11"))      # does the snapshot exist?
schema = {"type": "object", "additionalProperties": False, "required": ["label"],
          "properties": {"label": {"type": "string",
                                   "enum": ["leaning_cut", "neutral", "leaning_hike"]}}}
r = client.responses.create(
    model="gpt-5.2-2025-12-11",
    reasoning={"effort": "none"}, temperature=0, store=False,
    text={"format": {"type": "json_schema", "name": "test", "strict": True, "schema": schema}},
    input="Label this claim: 'Wage growth had been slowing further.'")
print(r.model, r.output_text)

