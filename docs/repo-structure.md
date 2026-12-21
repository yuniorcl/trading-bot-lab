trading-bot-lab/
├── CLAUDE.md
├── README.md
├── pyproject.toml
├── .env.example
├── .gitignore
│
├── .claude/
│   ├── skills/
│   └── agents/
│
├── docs/
│   ├── architecture.md
│   ├── roadmap.md
│   ├── trading-rules.md
│   └── decisions/
│
├── config/
│   ├── settings.yaml
│   ├── risk.yaml
│   └── strategies/
│
├── src/
│   └── trading_bot_lab/
│       ├── domain/
│       ├── engine/
│       ├── strategies/
│       ├── risk/
│       ├── brokers/
│       │   ├── base.py
│       │   ├── simulated.py
│       │   └── alpaca_paper.py
│       ├── market_data/
│       ├── backtesting/
│       ├── replay/
│       ├── analytics/
│       └── persistence/
│
├── dashboard/
│   ├── app.py
│   └── pages/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   └── regression/
│
├── data/
├── reports/
└── scripts/