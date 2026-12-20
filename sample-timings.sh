#!/usr/bin/env bash

set -euo pipefail

# Uses the default provider and that provider's default model
llmcmd exec -f ./samples/call_weather_tool.json --tools ./samples/agent_tools.json --timings ./timings.csv
llmcmd exec -f ./samples/call_python_tool.json --tools ./samples/agent_tools.json --timings ./timings.csv
llmcmd exec -f ./samples/call_web_search_tool.json --tools ./samples/agent_tools.json --timings ./timings.csv
llmcmd exec -f ./samples/multi_turn.json --tools ./samples/agent_tools.json --timings ./timings.csv
llmcmd exec -f ./samples/travel_planner.json --tools ./samples/agent_tools.json --timings ./timings.csv
llmcmd exec -f ./samples/explain_recursion.json --tools ./samples/agent_tools.json --timings ./timings.csv
llmcmd exec -f ./samples/longer_prompt.json --tools ./samples/agent_tools.json --timings ./timings.csv

# Uses another provider and that provider's default model
llmcmd exec -f ./samples/call_weather_tool.json --tools ./samples/agent_tools.json --timings ./timings.csv --provider ollama
llmcmd exec -f ./samples/call_python_tool.json --tools ./samples/agent_tools.json --timings ./timings.csv --provider ollama
llmcmd exec -f ./samples/call_web_search_tool.json --tools ./samples/agent_tools.json --timings ./timings.csv --provider ollama
llmcmd exec -f ./samples/multi_turn.json --tools ./samples/agent_tools.json --timings ./timings.csv --provider ollama
llmcmd exec -f ./samples/travel_planner.json --tools ./samples/agent_tools.json --timings ./timings.csv --provider ollama
llmcmd exec -f ./samples/explain_recursion.json --tools ./samples/agent_tools.json --timings ./timings.csv --provider ollama
llmcmd exec -f ./samples/longer_prompt.json --tools ./samples/agent_tools.json --timings ./timings.csv --provider ollama

