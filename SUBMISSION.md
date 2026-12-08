# Refund Judge — paste-ready Portal Projects form text

Copy each block into the matching field of the Portal's Projects
contribution form. Do not paste the repo URL until the repo is public.

## Title

Refund Judge

## One-liner (max 180 characters)

An AI jury on GenLayer that settles small refund disputes between buyers and sellers under a published policy — verdict and reasoning stored on-chain.

## Description (max 1000 characters)

Small online sellers and their buyers (Shopee/Tokopedia/WhatsApp shops) often fight over refunds — wrong item, damaged goods, never arrived — with no neutral judge. Refund Judge is a complete GenLayer app for that: either side opens a case, both paste their evidence, and an Intelligent Contract asks the validator jury to rule under a short published refund policy (v1.0). The verdict (refund / no refund) and the jury's reasoning are stored on-chain and shown publicly. Built with one Python Intelligent Contract (open_case, submit_evidence, rule with strict_eq consensus on a fixed-verdict JSON) plus a single-page frontend that files cases, lists them, and shows evidence and verdicts. Verdict-only on testnet — no escrow, no real money; escrow is the stated next step. Includes four seeded demo cases with expected verdicts.

## Repo URL

https://github.com/mochilkity-cmyk/refund-judge

<!-- TODO: replace with the real public repo URL after the repo is created
     and the contract is deployed. Also update CONFIG.CONTRACT_ADDRESS in
     frontend/index.html with the deployed contract address. -->
