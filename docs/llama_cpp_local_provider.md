# Optional llama.cpp local chat provider

Lumira can use an independently managed [llama.cpp](https://github.com/ggml-org/llama.cpp) server as an additional fixed-loopback OpenAI-compatible conversation provider.

## Scope

- Provider key: `llama_cpp`
- Model listing: `GET http://127.0.0.1:8080/v1/models`
- Chat: `POST http://127.0.0.1:8080/v1/chat/completions`
- Expected model identifier: the `data[].id` value returned by the local server.
- No cloud endpoint, remote host, credentials, model download or automatic executable launch is configured by this integration.

The upstream llama.cpp project is MIT-licensed. Its server documentation describes quantized CPU/GPU inference, OpenAI-compatible chat completions, and a Windows server that listens on loopback port 8080 by default:
- https://github.com/ggml-org/llama.cpp
- https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md

## Optional manual setup

Install or build llama.cpp separately from its official project and obtain a GGUF model from a source whose model license you have checked. Model weights are licensed separately from the llama.cpp software.

Start the server manually with a local model path and an explicit loopback bind, for example:

```powershell
llama-server.exe -m "D:\Models\your-model.gguf" --host 127.0.0.1 --port 8080 --ctx-size 2048
```

Use a model size and context limit that fit the laptop's available memory. Do not enable optional server tools for Lumira's model endpoint. Do not bind the server to `0.0.0.0` or a LAN address.

In Lumira, choose **llama.cpp**, enter the exact model ID returned by `GET /v1/models`, and perform the read-only model listing check first. The synthetic inference check is a separate, explicit operation and remains subject to Lumira's local inference and memory gates.

## Operational limits

- Lumira does not manage the llama.cpp process lifecycle in this increment. Start and stop it yourself.
- Lumira does not download GGUF files or llama.cpp binaries.
- Lumira does not bypass the existing local provider permission policy or memory gate.
- A successful model listing proves only that the server listed a model; it does not prove inference quality or that the model fits safely in RAM.
- The default 8080 port is fixed in this initial provider adapter. Custom ports are not configurable through the current model-selection contract.
- Model-specific chat templates and capabilities vary. Verify the selected model independently before relying on tool calling, JSON schemas or multimodal features.
