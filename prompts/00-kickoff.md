# Prompt de arranque — solo planificación

> Prompt histórico usado para revisar el paquete v0.1 (ya ejecutado). Para trabajo nuevo usa el flujo OpenSpec descrito en README.

Actúa como arquitecto sénior Python y especialista en ingeniería de sistemas de trading basados en eventos. Lee CLAUDE.md, README y docs/ completas, ADR, backlog y YAML. Inspecciona únicamente este repositorio. No implementes, no instales dependencias, no contactes APIs de broker, no crees credenciales ni modifiques archivos.

1. Resume el objetivo y las restricciones (simulación, independencia de Trading Assistant).
2. Detecta inconsistencias técnicas, dependencias, riesgos de investigación, seguridad y decisiones abiertas. Distingue hipótesis y hechos.
3. Evalúa si el stack puede simplificarse aún más y propone un MVP local. Mantén separación worker/UI y determinismo; no adoptes LEAN sin justificar.
4. Propón estructura inicial real, contratos mínimos y mecanismo de control UI/worker. No generes módulos vacíos.
5. Presenta el backlog de fase 0 (IDs, orden, estimaciones, archivos, pruebas, aceptación, dependencias y rollback) y cualquier ajuste al roadmap.
6. Revisa YAML, ADR y CLAUDE.md; indica ajustes propuestos sin aplicarlos. Confirma que no hay adaptadores live ni autorización de operar.
7. Pregunta por decisiones realmente bloqueantes; ofrece recomendación y alternativas.
8. Termina con «Espero aprobación de fase 0». No avances por tu cuenta.

Documentación funcional en español, código en inglés. No inventes pruebas ni rentabilidad. El usuario aprobará ejecución de cada fase por separado.
