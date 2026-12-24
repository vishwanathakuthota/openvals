# Getting started with OpenVals

OpenVals helps you check evaluation data, evaluate AI models and compare their performance. Start by validating the built-in `finance` dataset. You’ll see how OpenVals flags problems such as missing answers and duplicate prompts before you run a benchmark.

You need Python 3.10 or later and an internet connection for installation. This first check runs locally without a model, API key or customer data.

## 1. Create a Python environment

Open a terminal in your project folder. Choose the commands for your operating system.

**macOS or Linux**

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
```

**Windows PowerShell**

```powershell
py --version
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If the version is below 3.10, install a [newer Python release](https://www.python.org/downloads/) before creating the environment.

## 2. Install OpenVals

Run these commands in the same terminal on either platform.

```bash
python -m pip install openvals
openvals version
openvals --help
```

Check that the CLI displays a version and lists `validate-dataset` among its commands.

## 3. Validate the built-in dataset

```bash
openvals validate-dataset finance
```

Here’s an excerpt from OpenVals 0.6.1. Sample counts may change with the release.

```text
Status : Healthy
Samples: 10

Schema Validation
✔ Passed

Quality Validation
Empty Prompts      : 0
Empty Outputs      : 0
Duplicate Prompts  : 0
Short Prompts      : 0
Short Outputs      : 0
```

**Healthy** means the dataset passed the checks shown. OpenVals checked the structure of the records and looked for common data quality problems. A complete answer can still be factually wrong. Review the reference answers before using them to score a model.

## 4. Try your own data

If you already have an OpenVals evaluation dataset, replace the example path with your JSON or CSV file. Run one command for the format you use.

```bash
openvals validate-dataset "./data/questions.json"
openvals validate-dataset "./data/questions.csv"
```

Compare the sample count with your source file. If OpenVals flags duplicate prompts, check whether they are intentional. Repeated questions can give one topic extra weight in a benchmark.

## Troubleshooting

| Symptom | What to do |
| --- | --- |
| The terminal cannot find `openvals` | Activate the environment from step 1 again. Run `python -m pip show openvals` to check whether it is installed there. |
| The CLI does not list `validate-dataset` | Run `python -m pip install --upgrade openvals` in the active environment, then check `openvals --help` again. |
| OpenVals cannot find your file | Use the full file path inside quotes. Relative paths start from the terminal’s current folder. |

## Next steps

Run `openvals benchmark --help` to explore model comparison options, or follow the [Agent Monitoring guide](agent-monitoring.md) to work with local agents.

When you finish, run `deactivate`. In a new terminal, repeat only the activation command from step 1 to reuse the environment.

[GitHub](https://github.com/vishwanathakuthota/openvals) · [PyPI](https://pypi.org/project/openvals/)
