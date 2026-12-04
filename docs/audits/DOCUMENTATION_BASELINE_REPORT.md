# DOCUMENTATION_BASELINE_REPORT.md — Tech Cyan Desktop Advanced

**Fecha:** 2026-12-03  
**Rama:** main  
**HEAD:** 684dfd0 (test: F4-1 Bloque 6C - Verificación definitiva y remediación (EN REEVALUACIÓN))  
**Estado Git:** 3 archivos modificados, 14 eliminados, 5 sin seguimiento (ver `git status --short`)

---

## 1. Resumen del Baseline

| Métrica | Valor |
|---|---:|
| Total documentos inventariados | 89 |
| Documentos Markdown (.md) | 73 |
| Documentos texto (.txt) | 4 |
| Documentos JSON | 2 |
| Documentos PDF | 3 |
| Licencias (.txt) | 3 |
| Licencias (.md) | 1 |
| Otros (.pdf en testing) | 3 |

---

## 2. Estado Git Inicial

```text
Changes not staged for commit:
  deleted:    _tmp_check_reindex2.py
  deleted:    fix_test.py
  deleted:    fix_test2.py
  deleted:    fix_unicode.py
  deleted:    test_db.py
  deleted:    test_db2.py
  deleted:    test_import.py
  deleted:    test_output.txt
  deleted:    test_output_final.txt
  deleted:    test_results.txt
  deleted:    test_results2.txt
  modified:   vendor/document_engine/src/documental/cli.py
  deleted:    vendor/document_engine/src/documental/cli.py.e1_backup
  deleted:    vendor/document_engine/src/documental/cli.py.e2_backup
  deleted:    vendor/document_engine/src/documental/config.py.e1_backup
  modified:   vendor/document_engine/src/documental/document_engine_adapter.py
  modified:   vendor/document_engine/src/documental/query.py

Untracked files:
  F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md
  docs/audits/PROJECT_CLEANUP_RECONCILIATION_REPORT.md
  docs/audits/PROJECT_CLEANUP_REPORT.md
  scripts/tests/test_6c_d1_a7_a8.py
  scripts/tests/test_6c_e2e_integration.py
```

**Archivos modificados F4-1 (protegidos):**
- `vendor/document_engine/src/documental/cli.py`
- `vendor/document_engine/src/documental/document_engine_adapter.py`
- `vendor/document_engine/src/documental/query.py`

---

## 3. Inventario Documental Completo

| ID | Ruta | Tamaño | SHA-256 (16) | Formato | Categoría | Estado propuesto |
|---|---|---:|---|---|---|---|
| 1 | AGENTS.md | 8432 | 9e6368e336be510c | .md | Normativa | ACTIVE |
| 2 | AUDIT_REPORT.md | 14221 | 2509ff7cbdda0eec | .md | Histórica | HISTORICAL |
| 3 | AUDIT_SUMMARY.md | 3124 | 504cdd0e699413f7 | .md | Histórica | HISTORICAL |
| 4 | F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md | 15351 | c4bc1ff40baf821d | .md | Cierre 6C-R | CANONICAL |
| 5 | INFORME_IMPLEMENTACION_F4_0.md | 7471 | dbdbaccd5baf6974 | .md | Histórica | HISTORICAL |
| 6 | PROMPT_02_PLAN_DE_CORRECCION.md | 12258 | c41bc47e133c19ab | .md | Histórica | HISTORICAL |
| 6 | PROMPT_MAESTRO.md | 5507 | f369c40482de0fbf | .md | Prompt maestro | ACTIVE |
| 7 | README.md | 1794 | 994d73c8a993d338 | .md | Entrada | CANONICAL |
| 8 | docs/PROJECT_STATUS.md | 3573 | 8c726a8325102cab | .md | Estado | CANONICAL |
| 9 | docs/REFERENCES.md | 631 | ce74485233c035b3 | .md | Referencias | CANONICAL |
| 9 | docs/architecture/ARCHITECTURE.md | 1250 | 783016de64be3942 | .md | Arquitectura | CANONICAL |
| 10 | docs/architecture/DATA_MODEL.md | 2383 | 4c235ec0fe0ee764 | .md | Arquitectura | CANONICAL |
| 11 | docs/architecture/DOCUMENT_ENGINE.md | 1295 | 9765d31b369baa85 | .md | Arquitectura | CANONICAL |
| 12 | docs/architecture/SECURITY.md | 800 | 3b191cc44c74b584 | .md | Arquitectura | CANONICAL |
| 13 | docs/audits/E1_AUTHORIZATION_CHECKLIST.md | 10536 | ab8ada7ce7df4c74 | .md | Auditoría | HISTORICAL |
| 14 | docs/audits/ENGINE_INTEGRATION_GAPS.md | 28429 | 30526875a9e11441 | .md | Auditoría | HISTORICAL |
| 15 | docs/audits/ENGINE_REMEDIATION_PLAN.md | 77684 | 358815dd58d74b4b | .md | Auditoría | HISTORICAL |
| 16 | docs/audits/ENGINE_STATIC_AUDIT.md | 33091 | 647991d3d4aac682 | .md | Auditoría | HISTORICAL |
| 17 | docs/audits/F4_0_BACKUP_RECOVERY_REMEDIATION_REPORT.md | 15150 | e9c26a569ab7f5c7 | .md | F4-0 | HISTORICAL |
| 18 | docs/audits/F4_0_BLOCK_8_GIT_CONSOLIDATION_REPORT.md | 7828 | 55c67da20d5fe9df | .md | F4-0 | HISTORICAL |
| 19 | docs/audits/F4_0_CLEANUP_IMPLEMENTATION_REPORT.md | 12036 | a7b531ead356d31a | .md | F4-0 | HISTORICAL |
| 20 | docs/audits/F4_0_CLEANUP_RECOVERY_2C_REPORT.md | 17617 | c8bde98d8463ad66 | .md | F4-0 | HISTORICAL |
| 21 | docs/audits/F4_0_CLEANUP_RECOVERY_REPORT.md | 11573 | de1f669f44363fda | .md | F4-0 | HISTORICAL |
| 22 | docs/audits/F4_0_CLEANUP_REMEDIATION_REPORT.md | 14336 | 5d5b286967cf2c62 | .md | F4-0 | HISTORICAL |
| 23 | docs/audits/F4_0_CLI_CONNECTION_REPAIR_REPORT.md | 14612 | 68a3f7a67b2a3db7 | .md | F4-0 | HISTORICAL |
| 24 | docs/audits/F4_0_DTO_DEFAULT_NORMALIZATION_REPORT.md | 8041 | c8c04fec547f8d76 | .md | F4-0 | HISTORICAL |
| 25 | docs/audits/F4_0_FINAL_CLOSURE_AND_TRACEABILITY_REPORT.md | 32418 | f1dc4eefbf4b9862 | .md | F4-0 | HISTORICAL |
| 26 | docs/audits/F4_0_FINAL_CLOSURE_AUDIT.md | 20994 | 9a1cc3512548ea3d | .md | F4-0 | HISTORICAL |
| 27 | docs/audits/F4_0_IMPLEMENTATION_DISCREPANCIES_REPORT.md | 5442 | cd5dd8095b356ae4 | .md | F4-0 | HISTORICAL |
| 28 | docs/audits/F4_0_PENDING_TEST_REPORT.md | 12497 | 7d4f3fd6d95346f2 | .md | F4-0 | HISTORICAL |
| 29 | docs/audits/F4_0_RESULT_CONTRACT_REMEDIATION_REPORT.md | 12976 | 23af3e92d371e61e | .md | F4-0 | HISTORICAL |
| 30 | docs/audits/F4_0_SCOPE_DIAGNOSTIC_REPORT.md | 7153 | 9a858e34d5a313bd | .md | F4-0 | HISTORICAL |
| 31 | docs/audits/F4_0_SCOPE_DIAGNOSTIC_REPORT_V2.md | 12302 | 21c2f7c31b3c045d | .md | F4-0 | HISTORICAL |
| 32 | docs/audits/F4_0_TEST_ENVIRONMENT_DIAGNOSTIC.md | 20305 | bde789e3c580b637 | .md | F4-0 | HISTORICAL |
| 33 | docs/audits/F4_1_BLOCK_1_GUI_INTEGRATION_AUDIT.md | 27359 | 13a99bb3e221cf18 | .md | F4-1 | HISTORICAL |
| 34 | docs/audits/F4_1_BLOCK_2_GUI_INTEGRATION_DESIGN.md | 24748 | 53e7083a2f29b0e2 | .md | F4-1 | HISTORICAL |
| 34 | docs/audits/F4_1_BLOCK_3_GUI_INTEGRATION_IMPLEMENTATION.md | 12141 | 988413be8a841568 | .md | F4-1 | HISTORICAL |
| 35 | docs/audits/F4_1_BLOCK_4_GUI_LIFECYCLE_HARDENING_REPORT.md | 30818 | cc4d29a2faa23bb9 | .md | F4-1 | HISTORICAL |
| 36 | docs/audits/F4_1_BLOCK_4_MAINTENANCE_ROBUSTNESS_REPORT.md | 11592 | 54107e380c983ace | .md | F4-1 | HISTORICAL |
| 37 | docs/audits/F4_1_BLOCK_5B_2_RACE_CONDITION_REMEDIATION_REPORT.md | 7607 | 8dc75bb5f7fb3e97 | .md | F4-1 | HISTORICAL |
| 38 | docs/audits/F4_1_BLOCK_5B_3_FINALIZATION_SAFETY_REMEDIATION_REPORT.md | 18705 | 3b8d7886380410a2 | .md | F4-1 | HISTORICAL |
| 39 | docs/audits/F4_1_BLOCK_5B_4_WORKER_TERMINATION_AND_DESTROY_SAFETY_REPORT.md | 13311 | ceff31a6845f1b45 | .md | F4-1 | HISTORICAL |
| 40 | docs/audits/F4_1_BLOCK_5B_5_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md | 28446 | f7eb4ac9b2b60039 | .md | F4-1 | HISTORICAL |
| 41 | docs/audits/F4_1_BLOCK_5B_SHUTDOWN_COORDINATION_REMEDIATION_REPORT.md | 8383 | 57ad0842f106842a | .md | F4-1 | HISTORICAL |
| 42 | docs/audits/F4_1_BLOCK_5_GUI_REDESIGN_INTEGRATION_AND_VALIDATION_REPORT.md | 17246 | 81003a25bf986380 | .md | F4-1 | HISTORICAL |
| 43 | docs/audits/F4_1_BLOCK_5_INTEGRATION_VALIDATION_REPORT.md | 10381 | 655bd6e78910f493 | .md | F4-1 | HISTORICAL |
| 44 | docs/audits/F4_1_BLOCK_5_STABILIZATION_TEST_ADAPTATION_AND_ACCEPTANCE_REPORT.md | 18767 | b5dd6711d1c41e55 | .md | F4-1 | HISTORICAL |
| 45 | docs/audits/F4_1_BLOCK_6B_FINAL_AUDIT_REPORT.md | 13815 | d34169ad078542cb | .md | F4-1 | HISTORICAL |
| 46 | docs/audits/F4_1_BLOCK_6C_FINAL_CLOSURE_REPORT.md | 10549 | 1b6f94f2e04681a5 | .md | F4-1 | HISTORICAL |
| 46 | docs/audits/F4_1_BLOCK_6_REMEDIATION_REPORT.md | 10438 | e20556e9f6f0e07a | .md | F4-1 | HISTORICAL |
| 47 | docs/audits/PROJECT_CLEANUP_RECONCILIATION_REPORT.md | 13996 | 8a9e58e179203777 | .md | Cierre | CANONICAL |
| 48 | docs/audits/PROJECT_CLEANUP_REPORT.md | 10650 | a7737aaab90bb349 | .md | Cierre | CANONICAL |
| 48 | docs/audits/REMEDIATION_6P_CORRECTIONS.md | 10417 | 14bca1bee413cd45 | .md | F4-1 | HISTORICAL |
| 49 | docs/audits/REMEDIATION_6P_EVIDENCE.md | 19016 | 0fa57b008be76d30 | .md | F4-1 | HISTORICAL |
| 50 | docs/audits/REMEDIATION_6P_REPORT.md | 3244 | c097928edee83720 | .md | F4-1 | HISTORICAL |
| 51 | docs/decisions/ADR-001-platform.md | 109 | b2103b332f8e8d7a | .md | ADR | CANONICAL |
| 52 | docs/decisions/ADR-002-engine.md | 218 | 6c80ee3e84a21615 | .md | ADR | CANONICAL |
| 53 | docs/decisions/ADR-003-safety.md | 195 | 137b524c3c91919a | .md | ADR | CANONICAL |
| 54 | docs/decisions/ADR-004-local-first.md | 165 | 8e995b0c8ef853a8 | .md | ADR | CANONICAL |
| 55 | docs/decisions/ADR-005-ai.md | 245 | 42adad06241b61c8 | .md | ADR | CANONICAL |
| 56 | docs/decisions/ADR-006-extractor-license.md | 3734 | beae868f6b0f73e2 | .md | ADR | CANONICAL |
| 57 | docs/development/BASELINE_PLAN.md | 3416 | 2752e19988a6abc5 | .md | Plan | CANONICAL |
| 58 | docs/development/IMPLEMENTATION_ROADMAP.md | 659 | c23d92e687bc2532 | .md | Plan | CANONICAL |
| 59 | docs/development/MCP_DEVTOOLS_SPEC.md | 698 | ee6a35aa60c780af | .md | Plan | CANONICAL |
| 60 | docs/development/MCP_SETUP.md | 695 | cb0c76d6a74f2f54 | .md | Plan | CANONICAL |
| 61 | docs/development/QUALITY_AND_TESTING.md | 613 | f5dd1660bedfe9cf | .md | Calidad | CANONICAL |
| 62 | docs/PROJECT_STATUS.md | 3573 | 8c726a8325102cab | .md | Estado | CANONICAL |
| 63 | docs/REFERENCES.md | 631 | ce74485233c035b3 | .md | Referencias | CANONICAL |
| 63 | F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md | 15351 | c4bc1ff40baf821d | .md | Cierre | CANONICAL |
| 64 | INFORME_IMPLEMENTACION_F4_0.md | 7471 | dbdbaccd5baf6974 | .md | Histórica | HISTORICAL |
| 65 | PROMPT_02_PLAN_DE_CORRECCION.md | 12258 | c41bc47e133c19ab | .md | Histórica | HISTORICAL |
| 66 | PROMPT_MAESTRO.md | 5507 | f369c40482de0fbf | .md | Prompt | ACTIVE |
| 67 | README.md | 1794 | 994d73c8a993d338 | .md | Entrada | CANONICAL |
| 68 | licenses/AGPL-3.0.txt | 19715 | e438881eb29d1d77 | .txt | Licencia | PROTECTED |
| 69 | licenses/Apache-2.0.txt | 6310 | 89bcc118739f0ca2 | .txt | Licencia | PROTECTED |
| 70 | licenses/BSD-3-Clause.txt | 1525 | d9e40ec3cff0a346 | .txt | Licencia | PROTECTED |
| 71 | licenses/LICENSES.md | 2128 | 6310e35cbca722e2 | .md | Licencia | CANONICAL |
| 72 | opencode.json | 501 | 6bce07ac96c952ec | .json | Config | CANONICAL |
| 73 | testing/collection/ley.pdf | 999 | 05b3f66fe8b7cdb4 | .pdf | Datos prueba | PROTECTED |
| 74 | testing/collection/multi.pdf | 1346 | bb9571da58be7676 | .pdf | Datos prueba | PROTECTED |
| 75 | testing/collection/sample.pdf | 1479 | e7a059624df9cdd0 | .pdf | Datos prueba | PROTECTED |
| 76 | testing/reports/reporte_testing_real.txt | 1095 | 7fbad104e59695d7 | .txt | Histórica | HISTORICAL |
| 77 | .opencode/agents/architect.md | 252 | 470e75ff6c17f219 | .md | Config agente | ACTIVE |
| 78 | .opencode/agents/python-engineer.md | 293 | 799d77f30df4303f | .md | Config agente | ACTIVE |
| 79 | .opencode/agents/qa-engineer.md | 241 | 7530afd8f5279909 | .md | Config agente | ACTIVE |
| 79 | .opencode/agents/reviewer.md | 282 | 41abb83df4de0831 | .md | Config agente | ACTIVE |
| 80 | .opencode/agents/sqlite-specialist.md | 304 | a2be7edbae03d600 | .md | Config agente | ACTIVE |
| 81 | .opencode/skills/ai-provider-integration/SKILL.md | 974 | e1acb0dbd26cda5a | .md | Skill | ACTIVE |
| 82 | .opencode/skills/document-engine/SKILL.md | 314 | 32f6341e1bad479d | .md | Skill | ACTIVE |
| 83 | .opencode/skills/external-tools/SKILL.md | 1156 | 7a79bbf542479eaa | .md | Skill | ACTIVE |
| 84 | .opencode/skills/file-organizer/SKILL.md | 3090 | a30085075b774ac2 | .md | Skill | ACTIVE |
| 85 | .opencode/skills/mcp-devtools/SKILL.md | 630 | b2764c37ac23ff02 | .md | Skill | ACTIVE |
| 86 | .opencode/skills/packaging-windows/SKILL.md | 1143 | 5917994c93367014 | .md | Skill | ACTIVE |
| 87 | .opencode/skills/sqlite-data-safety/SKILL.md | 1328 | 2863576a78ff81e1 | .md | Skill | ACTIVE |
| 88 | .opencode/skills/testing-quality/SKILL.md | 2017 | f538eef8ab7fae77 | .md | Skill | ACTIVE |
| 89 | opencode.json | 501 | 6bce07ac96c952ec | .json | Config | CANONICAL |

---

## 3. Documentos Canónicos Identificados

| Documento | Tipo | Ubicación | Estado |
|---|---|---|---|
| AGENTS.md | Normativa | Raíz | ACTIVE |
| README.md | Entrada | Raíz | CANONICAL |
| F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md | Cierre 6C-R | Raíz | CANONICAL |
| PROJECT_CLEANUP_REPORT.md | Limpieza | docs/audits/ | CANONICAL |
| PROJECT_CLEANUP_RECONCILIATION_REPORT.md | Reconciliación | docs/audits/ | CANONICAL |
| PROJECT_STATUS.md | Estado | docs/ | CANONICAL |
| REFERENCES.md | Referencias | docs/ | CANONICAL |
| BASELINE_PLAN.md | Plan | docs/development/ | CANONICAL |
| IMPLEMENTATION_ROADMAP.md | Plan | docs/development/ | CANONICAL |
| QUALITY_AND_TESTING.md | Calidad | docs/development/ | CANONICAL |
| ARCHITECTURE.md | Arquitectura | docs/architecture/ | CANONICAL |
| DATA_MODEL.md | Arquitectura | docs/architecture/ | CANONICAL |
| DOCUMENT_ENGINE.md | Arquitectura | docs/architecture/ | CANONICAL |
| SECURITY.md | Arquitectura | docs/architecture/ | CANONICAL |
| ADR-001 a ADR-006 | Decisiones | docs/decisions/ | CANONICAL |
| QUALITY_AND_TESTING.md | Calidad | docs/development/ | CANONICAL |
| F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md | Cierre 6C-R | Raíz | CANONICAL |
| PROJECT_CLEANUP_REPORT.md | Limpieza | docs/audits/ | CANONICAL |
| PROJECT_CLEANUP_RECONCILIATION_REPORT.md | Reconciliación | docs/audits/ | CANONICAL |

---

## 4. Documentos Históricos (F4-0 / F4-1)

- **F4-0:** 16 informes en `docs/audits/` (ENGINE_*, F4_0_*)
- **F4-1:** 21 informes en `docs/audits/` (F4_1_BLOCK_*)
- **Prompts:** PROMPT_02_PLAN_DE_CORRECCION.md, PROMPT_MAESTRO.md

---

## 5. Documentos Protegidos

| Archivo | Tipo | Protección |
|---|---|---|
| None, None-shm, None-wal | Artefactos F-01 | NO TOCAR |
| testing/collection/*.pdf | PDFs prueba | NO MODIFICAR |
| testing/database/documents.db | BD real | NO MODIFICAR |
| licenses/*.txt | Licencias | NO MODIFICAR |
| vendor/document_engine/src/documental/cli.py | Código F4-1 | MODIFICADO F4-1 |
| vendor/document_engine/src/documental/document_engine_adapter.py | Código F4-1 | MODIFICADO F4-1 |
| vendor/document_engine/src/documental/query.py | Código F4-1 | MODIFICADO F4-1 |

---

## 6. Duplicados Candidatos (por nombre/contenido)

| Candidato | Tipo | Acción |
|---|---|---|
| F4-1_BLOCK_6C_FINAL_CLOSURE_REPORT.md vs F4-1_BLOCK_6C_R_FINAL_CLOSURE_REPORT.md | Posible duplicado semántico | Verificar |
| F4_0_SCOPE_DIAGNOSTIC_REPORT.md vs F4_0_SCOPE_DIAGNOSTIC_REPORT_V2.md | Versión | Verificar |
| REMEDIATION_6P_REPORT.md vs REMEDIATION_6P_CORRECTIONS.md | Relacionados | Verificar |

---

## 7. Documentos Sin Clasificar

| Archivo | Motivo |
|---|---|
| #opencode.json / opencode.json | Config OpenCode - revisar si doc |
| .opencode/agents/*.md | Config agentes - no docs proyecto |
| .opencode/skills/*.md | Skills - no docs proyecto |
| AUDIT_REPORT.md / AUDIT_SUMMARY.md | Raíz - posibles duplicados con docs/audits/ |
| INFORME_IMPLEMENTACION_F4_0.md | En español, en raíz - revisar |

---

## 8. Próximos Pasos

1. **Fase 1:** Completar inventario con DOCUMENTATION_INVENTORY.md
2. **Fase 2:** Clasificación y análisis de duplicados/contradicciones
3. **Fase 3:** Reglas de archivado y eliminación
4. **Fase 4:** Proponer estructura objetivo
5. **Fase 5-6:** Actualizar docs canónicos (PROJECT_STATUS, README, etc.)
6. **Fase 7:** Tratamiento especial F4-0/F4-1
7. **Fase 8:** Prompts
8. **Fase 9:** Enlaces y referencias
9. **Fase 9:** Validación final
10. **Fase 10:** Informe final DOCUMENTATION_FINAL_AUDIT.md

---

*Baseline generado: 2026-12-03 | HEAD: 684dfd0 | Rama: main*