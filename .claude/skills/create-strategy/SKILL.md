---
name: create-strategy
description: "Definir e implementar una estrategia versionada solo cuando se apruebe su fase."
disable-model-invocation: true
---

Lee CLAUDE.md, docs/status.md y el backlog de la fase. Argumentos opcionales del usuario: estrategia, run_id, fase, dataset o sesión. Si falta un parámetro esencial, pregunta. Esta skill no concede acceso externo ni permisos de edición. No operar en real, no activar Paper por sí sola ni inventar pruebas.

## Pasos
1. Identifica hipótesis, lado, universo, sesión y parámetros disponibles en ese instante.
2. Especifica trigger, invalidación, sizing, salida, no-trade, costes, locates/SSR aplicables y condiciones de ownership.
3. Prepara ejemplos positivos, negativos y límites, tests de causalidad y fixtures sin red.
4. Propón YAML y versión; tras aprobación implementa regla pura, tests y manifiesto. Mantén disabled por defecto.

## Entregable
Ficha de estrategia, cambios aprobados, tests observados y decisiones abiertas.
