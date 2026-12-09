# Tech Stack

- Python, Pydantic.
- Langchain, Langgraph, evals
- commandcode api
  curl https://api.commandcode.ai/provider/v1/responses \
  -H "Authorization: Bearer <CMD_API_KEY>" \
  -H "Content-Type: application/json" \
  -d '{
  "model": "deepseek/deepseek-v4-flash",
  "input": "Write a haiku about race conditions."
  }'

  ** find best according to project**
