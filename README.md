<a id="readme-top"></a>

<!-- PROJECT SHIELDS -->
[![Contributors][contributors-shield]][contributors-url]
[![Forks][forks-shield]][forks-url]
[![Stargazers][stars-shield]][stars-url]
[![Issues][issues-shield]][issues-url]
[![MIT License][license-shield]][license-url]

<!-- PROJECT LOGO -->
<br />
<div align="center">
  <a href="https://gg-selling-ez.app">
    <img src="frontend/public/gg-selling-ez.jpeg" alt="gg-selling-ez logo" width="320">
  </a>

  <h3 align="center">gg-selling-ez</h3>

  <p align="center">
    A second-hand marketplace where AI lists the item and a sales agent negotiates the price.
    <br />
    <a href="docs/README.md"><strong>Read the docs »</strong></a>
    <br />
    <br />
    <a href="https://gg-selling-ez.app">View the storefront</a>
    &middot;
    <a href="https://t.me/gg_selling_ez_bot">Sell on Telegram</a>
    &middot;
    <a href="https://github.com/jleongdev/gg-selling-ez/issues/new?labels=bug">Report a bug</a>
    &middot;
    <a href="https://github.com/jleongdev/gg-selling-ez/issues/new?labels=enhancement">Request a feature</a>
  </p>
</div>

<!-- TABLE OF CONTENTS -->
<details>
  <summary>Table of Contents</summary>
  <ol>
    <li>
      <a href="#about-the-project">About the project</a>
      <ul>
        <li><a href="#built-with">Built with</a></li>
      </ul>
    </li>
    <li>
      <a href="#getting-started">Getting started</a>
      <ul>
        <li><a href="#prerequisites">Prerequisites</a></li>
        <li><a href="#installation">Installation</a></li>
      </ul>
    </li>
    <li><a href="#usage">Usage</a></li>
    <li><a href="#roadmap">Roadmap</a></li>
    <li><a href="#contributing">Contributing</a></li>
    <li><a href="#license">License</a></li>
    <li><a href="#contact">Contact</a></li>
    <li><a href="#acknowledgments">Acknowledgments</a></li>
  </ol>
</details>

<!-- ABOUT THE PROJECT -->
## About the project

The team built gg-selling-ez for the [YTL AI Labs / ILMU Hackathon](https://hackathon.ilmu.ai/competitions/2).

Selling a used item on Carousell, Facebook Marketplace or Mudah.my takes manual work.
The seller writes the title and the description, researches the price, and answers every buyer.
gg-selling-ez does this work for the seller.

**Seller flow (Telegram bot):**
1. The seller sends item photos to the Telegram bot.
2. The AI writes a draft in English, Malay and Chinese, with a title, description, condition, listing price and floor price.
3. The seller approves the draft. The backend publishes the item and sends the live URL.
4. When the item sells, the bot sends the buyer's delivery details.
5. The seller taps **Mark as Shipped** and sends the tracking number. The buyer gets the tracking link by email and in the chat.

**Buyer flow (storefront):**
1. The buyer browses the storefront.
2. The buyer negotiates with the sales agent in real time, or taps **Buy now** at the listed price.
3. The server enforces the floor price. The agent never sees it.
4. The buyer pays through Stripe Checkout and confirms the saved delivery details.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

### Built with

* [![Next][Next.js]][Next-url]
* [![React][React.js]][React-url]
* [![Tailwind][Tailwind]][Tailwind-url]
* [![FastAPI][FastAPI]][FastAPI-url]
* [![LangGraph][LangGraph]][LangGraph-url]
* [![Supabase][Supabase]][Supabase-url]
* [![Redis][Redis]][Redis-url]
* [![Stripe][Stripe]][Stripe-url]
* [![Telegram][Telegram]][Telegram-url]
* [![Vercel][Vercel]][Vercel-url]

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- GETTING STARTED -->
## Getting started

The repository is a monorepo:

| Folder | Contents |
| --- | --- |
| `backend/` | FastAPI modular monolith: catalog, billing, negotiation agent, Telegram webhook |
| `frontend/` | Next.js buyer storefront |
| `admin/` | Next.js Admin Console |
| `supabase/` | Database migrations and auth email templates |
| `docs/` | Specs, ADRs, PRDs and the OpenAPI contract |

### Prerequisites

The setup script installs these tools for you:

* `mise`, `uv`, `bun`, `node`
* Docker or OrbStack, and Redis on macOS
* `infisical`, `lefthook`, `supabase`

You need an [Infisical](https://infisical.com) account with access to the project secrets.
Without Infisical, copy `backend/.env.example` to `backend/.env` and fill in the values.

### Installation

1. Clone the repository.
   ```sh
   git clone https://github.com/jleongdev/gg-selling-ez.git
   cd gg-selling-ez
   ```
2. Run the setup script. It creates `backend/.venv`, installs git hooks and runs `infisical login`.
   ```sh
   # macOS
   chmod +x scripts/setup.sh && ./scripts/setup.sh

   # Windows (PowerShell)
   powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1
   ```
3. Open a new terminal. Start the local stack.
   ```sh
   mise run dev
   ```

| Service | URL |
| --- | --- |
| Storefront | `http://localhost:3000` |
| Backend API and Swagger UI | `http://localhost:8000/docs` |
| Local email sink (Mailpit) | `http://localhost:8025` |

These are the default ports. When a port is busy, `mise run dev` uses the next free port.

* Run `mise run dev:ports:show` to see the ports in use.
* Run `mise run stop` to stop the backend and the frontend.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- USAGE -->
## Usage

Run these commands from the repository root:

```sh
mise run dev            # Start Redis, Mailpit, FastAPI and the storefront
mise run dev:telegram   # Poll the dev Telegram bot and forward updates to the local API
mise run test           # Run the backend and frontend test suites
mise run lint           # Run the backend and frontend linters
mise run typecheck      # Typecheck the frontend
mise run db:validate    # Validate Supabase migration file names and versions
mise run docs:openapi   # Regenerate docs/api/openapi.json
```

* Read the API contract in [docs/api/openapi.json](docs/api/openapi.json) or at `http://localhost:8000/docs`.
* Read the feature specs in [docs/specs/](docs/specs/).
* Read the architecture decisions in [docs/adr/](docs/adr/).

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ROADMAP -->
## Roadmap

- [x] Telegram listing agent with album photos and 3-language drafts
- [x] Storefront with real-time negotiation and a server-side floor price
- [x] Stripe Checkout, Buy now, and a payment card in the chat
- [x] Sign-up confirmation, buyer onboarding and saved delivery details
- [x] Seller shipping updates with tracking links for the buyer
- [ ] Seller payouts after delivery
- [ ] Listings on more marketplaces

See the [open issues](https://github.com/jleongdev/gg-selling-ez/issues) for the full list.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- CONTRIBUTING -->
## Contributing

Read [AGENTS.md](AGENTS.md) before you change code or documentation.

1. Write or update a spec in `docs/specs/` before you build a feature.
2. Create a branch (`git checkout -b feat/your-feature`).
3. Commit your changes (`git commit -m "feat: add your feature"`).
4. Push the branch (`git push origin feat/your-feature`).
5. Open a pull request. Make sure CI passes.

Write all documentation in **ASD-STE100 Simplified Technical English**.

### Team

| Member | Role | PRD |
| --- | --- | --- |
| **Terry** | PM and backend | [PRD-TERRY](docs/prd/PRD-TERRY-backend-refactor.md) |
| **EX** | Frontend | [PRD-EX](docs/prd/PRD-EX-frontend.md) |
| **Jackson** | Telegram bot and listing agent | [PRD-JACKSON](docs/prd/PRD-JACKSON-telegram-bot.md) |
| **Jerry** | DevOps | [PRD-JERRY](docs/prd/PRD-JERRY-devops.md) |

<a href="https://github.com/jleongdev/gg-selling-ez/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=jleongdev/gg-selling-ez" alt="Contributors" />
</a>

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- LICENSE -->
## License

Distributed under the MIT License. See [LICENSE](LICENSE) for more information.

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- CONTACT -->
## Contact

* Storefront: [gg-selling-ez.app](https://gg-selling-ez.app)
* Telegram bot: [@gg_selling_ez_bot](https://t.me/gg_selling_ez_bot)
* Project link: [github.com/jleongdev/gg-selling-ez](https://github.com/jleongdev/gg-selling-ez)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- ACKNOWLEDGMENTS -->
## Acknowledgments

* [YTL AI Labs / ILMU Hackathon](https://hackathon.ilmu.ai/competitions/2)
* [Best-README-Template](https://github.com/othneildrew/Best-README-Template)
* [Shields.io](https://shields.io)
* [Lucide icons](https://lucide.dev)

<p align="right">(<a href="#readme-top">back to top</a>)</p>

<!-- MARKDOWN LINKS & IMAGES -->
[contributors-shield]: https://img.shields.io/github/contributors/jleongdev/gg-selling-ez.svg?style=for-the-badge
[contributors-url]: https://github.com/jleongdev/gg-selling-ez/graphs/contributors
[forks-shield]: https://img.shields.io/github/forks/jleongdev/gg-selling-ez.svg?style=for-the-badge
[forks-url]: https://github.com/jleongdev/gg-selling-ez/network/members
[stars-shield]: https://img.shields.io/github/stars/jleongdev/gg-selling-ez.svg?style=for-the-badge
[stars-url]: https://github.com/jleongdev/gg-selling-ez/stargazers
[issues-shield]: https://img.shields.io/github/issues/jleongdev/gg-selling-ez.svg?style=for-the-badge
[issues-url]: https://github.com/jleongdev/gg-selling-ez/issues
[license-shield]: https://img.shields.io/github/license/jleongdev/gg-selling-ez.svg?style=for-the-badge
[license-url]: https://github.com/jleongdev/gg-selling-ez/blob/main/LICENSE
[Next.js]: https://img.shields.io/badge/next.js-000000?style=for-the-badge&logo=nextdotjs&logoColor=white
[Next-url]: https://nextjs.org/
[React.js]: https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB
[React-url]: https://react.dev/
[Tailwind]: https://img.shields.io/badge/Tailwind_CSS-0F172A?style=for-the-badge&logo=tailwindcss&logoColor=38BDF8
[Tailwind-url]: https://tailwindcss.com/
[FastAPI]: https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white
[FastAPI-url]: https://fastapi.tiangolo.com/
[LangGraph]: https://img.shields.io/badge/LangGraph-1C3C3C?style=for-the-badge&logo=langchain&logoColor=white
[LangGraph-url]: https://www.langchain.com/langgraph
[Supabase]: https://img.shields.io/badge/Supabase-3FCF8E?style=for-the-badge&logo=supabase&logoColor=white
[Supabase-url]: https://supabase.com/
[Redis]: https://img.shields.io/badge/Redis-DC382D?style=for-the-badge&logo=redis&logoColor=white
[Redis-url]: https://redis.io/
[Stripe]: https://img.shields.io/badge/Stripe-635BFF?style=for-the-badge&logo=stripe&logoColor=white
[Stripe-url]: https://stripe.com/
[Telegram]: https://img.shields.io/badge/Telegram_Bot-26A5E4?style=for-the-badge&logo=telegram&logoColor=white
[Telegram-url]: https://core.telegram.org/bots/api
[Vercel]: https://img.shields.io/badge/Vercel-000000?style=for-the-badge&logo=vercel&logoColor=white
[Vercel-url]: https://vercel.com/
