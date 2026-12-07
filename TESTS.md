# TESTS.md — Estrategia y contrato de pruebas

## 1. Propósito

Definir cómo validar cambios de frontend, backend e integración en la aplicación de escritorio Windows 11 basada en Python y CustomTkinter.

El objetivo es detectar regresiones y producir evidencia reproducible, no maximizar artificialmente el número de pruebas PASS.

## 2. Principios

- Probar comportamiento observable.
- Preferir pruebas deterministas.
- Aislar filesystem, base de datos, red y otros recursos.
- Reutilizar fixtures existentes.
- Mantener las aserciones significativas.
- No eliminar ni debilitar pruebas para conseguir una suite verde.
- No confundir inspección estática con ejecución.
- No contabilizar pruebas omitidas como aprobadas.
- Ejecutar primero las pruebas más específicas.

## 3. Inventario antes de probar

Antes de crear pruebas:

1. Identificar framework y configuración de tests existentes.
2. Revisar convenciones de nombres y fixtures.
3. Localizar pruebas del módulo y de sus consumidores.
4. Identificar marcadores, exclusiones y requisitos de entorno.
5. Comprobar si el comportamiento ya está cubierto.
6. Evitar duplicar casos equivalentes sin una razón.

No introducir un segundo framework de pruebas sin autorización.

## 4. Clasificación

Clasificar cuando corresponda:

- Unitarias: función o clase aislada.
- Integración: interacción real entre módulos controlados.
- Contrato: firma, tipos y semántica de interfaces.
- GUI: creación, eventos y ciclo de vida de widgets.
- GUI headless (mocks): válida para comportamiento observable — callbacks, colas, flags, exclusión mutua, loading. NO válida para fidelidad visual Windows, destrucción real de widgets, ni TclError tras destroy(). Reportar como `HEADLESS_MOCK` en evidencia.
- Regresión: protección de comportamientos existentes.
- Windows: validación específica del sistema operativo (requiere display interactivo, CustomTkinter real).
- Empaquetado: ejecución de la aplicación distribuida.

No afirmar que una prueba GUI real se ejecutó si el entorno es headless o no dispone de Windows.

## 5. Aislamiento

- Utilizar `tmp_path` o mecanismo equivalente para archivos temporales.
- Utilizar bases de datos temporales y esquemas aislados.
- Simular red, proveedores y servicios externos.
- Restaurar monkeypatches y mocks.
- Limpiar recursos creados por la prueba.
- Evitar estado global mutable compartido.
- No depender del orden de ejecución.
- Evitar sleeps arbitrarios; preferir eventos, barreras o sincronización determinista.
- No utilizar colecciones, documentos, credenciales ni bases de datos reales.

## 6. Pruebas CustomTkinter

Según el cambio, verificar:

- Construcción e inicialización.
- Navegación y callbacks.
- Validación de entradas.
- Estados enabled/disabled.
- Diálogos y confirmaciones.
- Actualización de resultados.
- Manejo de excepciones.
- Cierre de ventanas.
- Workers, colas y cancelación.
- Ausencia de actualizaciones sobre widgets destruidos.
- Ausencia de bloqueo del hilo principal.

Las pruebas que requieren display deben declarar esa dependencia. Distinguir pruebas headless, pruebas con display virtual y pruebas manuales en Windows.

### Template: Test Ausencia Actualización Widget Destruido

```python
@pytest.mark.isolated
def test_no_update_on_destroyed_widget():
    """Verificar que callback no actualiza widget tras destroy()."""
    ctx = TestContext()
    ctx.setup()
    # 1. Iniciar operación async
    ctx.app._on_some_operation()
    # 2. Destruir vista/widget objetivo
    ctx.app._switch_view("other")  # o ctx.app.target_widget.destroy()
    # 3. Procesar cola (simula resultado tardío)
    ctx.app._process_job_queue()
    # 4. Verificar: no excepción TclError, no actualización en widget destruido
    assert ctx.app.target_widget.winfo_exists() == False  # o mock equivalent
    # 5. Verificar: flag liberado, estado consistente
    assert ctx.app._operation_running == False
```

**Nota**: Requiere infraestructura mock que simule `winfo_exists() == False` / captura de `TclError`. Si no disponible, documentar como `NOT_RUN` con justificación técnica. Ver `HEADLESS_MOCK` en §10. **No declarar P2-T4 completado** sin validación en GUI real Windows.

## 7. Pruebas backend

Según el cambio, verificar:

- Entradas válidas e inválidas.
- Reglas de negocio.
- Resultados y tipos.
- Excepciones y advertencias.
- Persistencia y consultas.
- Transacciones y rollback.
- Integridad de datos.
- Cancelación y concurrencia.
- Integraciones simuladas.
- Cierre de recursos.

Cuando se prueben transacciones, utilizar la implementación real de la unidad de trabajo sobre una base temporal si el objetivo es validar esa unidad de trabajo. Un mock que lanza una excepción no demuestra rollback real.

## 8. Ejecución progresiva

Orden recomendado:

1. Pruebas nuevas o directamente afectadas.
2. Pruebas del módulo.
3. Pruebas de integración relacionadas.
4. Regresiones de consumidores.
5. Suite completa cuando el alcance lo justifique.
6. Validación manual/Windows cuando sea necesaria.

No ejecutar la suite completa después de cada cambio trivial. No omitirla cuando el cambio afecte contratos compartidos o componentes transversales.

## 9. Reproducción y tratamiento de fallos

Ante un fallo:

1. Registrar el ID exacto.
2. Reproducirlo con el comando mínimo.
3. Determinar si es reproducible o intermitente.
4. Revisar contaminación de estado, orden, fixtures y concurrencia.
5. Comparar con baseline si existe evidencia.
6. Corregir la causa sin eliminar aserciones.
7. Repetir el caso y las pruebas relacionadas.

No etiquetar un fallo como preexistente sin comparación válida con baseline.

## 10. Estados permitidos

- `PASS`: prueba ejecutada y todas sus aserciones satisfechas.
- `FAIL`: prueba ejecutada y una o más aserciones fallaron.
- `ERROR`: la ejecución terminó por una excepción o error no tratado.
- `NOT_RUN`: no se ejecutó.
- `SKIPPED`: el framework la omitió explícitamente.
- `BLOCKED`: no pudo ejecutarse por una condición externa.
- `INCONCLUSIVE`: la evidencia no permite concluir.
- `HEADLESS_MOCK`: prueba ejecutada en entorno headless con mocks; válida para comportamiento observable (callbacks, colas, flags), NO para fidelidad visual Windows, destrucción real de widgets, ni TclError tras destroy().

Solo `PASS` cuenta como aprobada.

## 11. Evidencia obligatoria

Para cada comando de pruebas, registrar:

- Comando exacto.
- Directorio de ejecución.
- Entorno relevante (Python, SO, display, configuración).
- Fecha/hora si la convención del proyecto lo requiere.
- Número recolectado, ejecutado y resultados por estado.
- IDs de fallos.
- Salida relevante o ruta del log/JUnit.
- Duración, cuando esté disponible.

No reconciliar conteos mediante estimaciones. Explicar diferencias entre tests recolectados, únicos, parametrizados, ejecutados y reportados por plugins.

## 12. Criterios de aceptación

La validación es suficiente cuando:

- Se ejecutaron los casos exigidos por el alcance.
- Los resultados están reconciliados.
- Los fallos están explicados y no ocultos.
- Los estados no ejecutados están identificados.
- No se debilitaron pruebas existentes.
- Existe evidencia reproducible.
- Las limitaciones del entorno están explícitas.

Una suite parcialmente aprobada no debe reportarse como totalmente PASS.
