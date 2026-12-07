# FRONTEND.md — Contrato de interfaz CustomTkinter

## 1. Propósito

Definir las reglas para desarrollar, corregir y validar la interfaz de la aplicación de escritorio para Windows 11, implementada con Python y CustomTkinter.

Este documento es un contrato de trabajo para los agentes y desarrolladores. No autoriza por sí mismo cambios de alcance, arquitectura o tecnología.

## 2. Principios

1. Preservar los flujos funcionales existentes.
2. Mantener la identidad visual y los patrones ya establecidos en el proyecto.
3. Priorizar claridad, consistencia, accesibilidad y estabilidad.
4. Separar presentación de lógica de negocio.
5. Reutilizar componentes antes de crear otros.
6. Evitar rediseños globales durante correcciones puntuales.
7. No introducir dependencias visuales nuevas sin autorización.

## 3. Inspección antes de modificar

Antes de editar una vista o componente:

- Localizar su punto de entrada y ciclo de vida.
- Identificar quién lo crea, muestra, oculta y destruye.
- Revisar callbacks, bindings, comandos y eventos.
- Identificar servicios invocados y formato de sus resultados.
- Buscar componentes equivalentes reutilizables.
- Revisar pruebas relacionadas.
- Comprobar si existen cambios locales previos en los archivos.

No asumir que una vista es independiente solo porque esté en un archivo separado.

## 4. Estructura y responsabilidades

Respetar la organización real del repositorio. No imponer una estructura nueva si ya existe una convención.

Responsabilidades típicas:

- Ventana principal: composición, navegación y ciclo de vida global.
- Vistas/paneles: presentación de una sección funcional.
- Componentes reutilizables: controles visuales comunes.
- Diálogos: confirmaciones, formularios y mensajes contextuales.
- Controladores/coordinadores: coordinación de eventos, si la arquitectura los contempla.
- Servicios: lógica de aplicación fuera de los widgets.

No crear capas o clases adicionales solo por preferencia estilística.

## 5. CustomTkinter y consistencia visual

- Utilizar los widgets CustomTkinter establecidos por el proyecto.
- Mantener consistencia de tipografía, tamaños, espaciado, colores, bordes, radios e iconografía.
- Respetar el tema claro/oscuro y la paleta existente.
- Mantener estados visuales coherentes: normal, hover, focus, disabled, loading, success y error cuando apliquen.
- Mantener textos legibles y evitar truncamientos involuntarios.
- Comprobar formularios, tablas/listas, diálogos y vistas con contenido largo.
- No introducir estilos aislados que rompan el sistema visual.

No cambiar el tema global, paleta, tipografía ni sistema de componentes como parte de una corrección menor, salvo que el pedido lo requiera.

## 6. Geometría y adaptación a Windows 11

Cuando aplique, verificar:

- Resoluciones y tamaños de ventana habituales.
- Redimensionamiento y comportamiento de layouts.
- Escalado DPI y tamaños de fuente.
- Pantallas con escalados diferentes.
- Unicode y caracteres acentuados.
- Rutas y diálogos nativos de Windows.
- Foco, tabulación y navegación por teclado.
- Ventanas secundarias, modal/transient y orden de apilamiento.
- Persistencia de preferencias visuales, si existe.

Evitar coordenadas rígidas cuando el patrón existente permita layouts adaptables. No modificar dimensiones globales sin comprobar el impacto sobre las vistas.

## 7. Hilo principal y concurrencia visual

Tkinter y CustomTkinter requieren que las operaciones de interfaz se gestionen desde el hilo principal.

- No ejecutar operaciones prolongadas en callbacks del hilo UI.
- Reutilizar workers, colas, eventos y mecanismos de cancelación existentes.
- Los workers no deben modificar widgets directamente.
- Entregar resultados al hilo UI mediante el mecanismo seguro ya adoptado por el proyecto.
- Evitar polling excesivo o callbacks que continúen después de destruir la vista.
- Gestionar excepciones del worker y mostrar estados comprensibles.
- Evitar iniciar dos veces una misma operación si no está permitido.
- Respetar el protocolo de cierre: cancelar o esperar workers según el contrato existente.
- No cerrar servicios o adaptadores mientras un worker todavía los utiliza.

No introducir un segundo sistema de concurrencia ni cambiar el mecanismo de shutdown sin autorización.

### 7.x Loading en Componentes Compuestos

Para indicar carga en componentes que combinan múltiples widgets (ej. `StatusIndicator` con label + dot), usar el patrón estándar:

```python
class StatusIndicator:
    def set_loading(self, loading: bool):
        if loading:
            # Guardar estado previo para restauración
            self._prev_text = self.label.cget("text")
            self._prev_dot_color = self.dot.cget("text_color")
            self.label.configure(text="Actualizando...")
            self.dot.configure(text_color=COLORS["cyan_primary"])
        else:
            # Restaurar estado previo
            if hasattr(self, '_prev_text'):
                self.label.configure(text=self._prev_text)
            if hasattr(self, '_prev_dot_color'):
                self.dot.configure(text_color=self._prev_dot_color)
```

El código que invoca `set_loading(False)` **debe** llamar a `set_status()` inmediatamente después para reflejar éxito, error o advertencia según el resultado de la operación. No crear nuevos patrones de loading sin autorización. Reutilizar `StatusIndicator.set_loading(bool)` para componentes compuestos; para botones usar `ModernButton.set_loading(bool)` si existe.

## 8. Estados y errores

Las vistas deben representar correctamente, cuando corresponda:

- Estado inicial/vacío.
- Carga/en ejecución (loading).
- Éxito.
- Error.
- Advertencia.
- Cancelación.
- Deshabilitado/no disponible.

No convertir advertencias en errores ni ocultar fallos. Los mensajes para el usuario deben ser claros; los detalles técnicos deben registrarse mediante el sistema de logging existente sin filtrar secretos.

## 9. Accesibilidad y usabilidad

- Etiquetar controles de manera comprensible.
- Mantener contraste suficiente conforme al tema existente.
- No depender exclusivamente del color para comunicar estados.
- Permitir navegación por teclado cuando sea compatible con los controles.
- Evitar botones ambiguos y acciones destructivas sin confirmación.
- Mantener consistencia en confirmaciones y mensajes.

## 10. Pruebas frontend

Consultar `TESTS.md`. Según el cambio, validar:

- Construcción de la vista.
- Inicialización y destrucción.
- Navegación.
- Callbacks y eventos.
- Validación de entradas.
- Estados visuales.
- Diálogos.
- Manejo de errores.
- Workers, colas y cancelación.
- Ausencia de actualización sobre widgets destruidos (ver `TESTS.md` §6.7).

Una prueba unitaria no demuestra por sí sola fidelidad visual en Windows. Identificar claramente si la validación fue automatizada, manual, headless o realizada en un entorno Windows con interfaz gráfica.

## 11. Criterios de aceptación

Una modificación frontend se acepta cuando:

- Mantiene los flujos no afectados.
- Los controles ejecutan la acción prevista.
- Los resultados se presentan correctamente.
- Los errores y advertencias son distinguibles.
- La interfaz no se bloquea por operaciones prolongadas.
- Se respeta el ciclo de vida de widgets y workers.
- No introduce cambios visuales colaterales injustificados.
- Las pruebas aplicables se ejecutaron y reportaron con evidencia.

## 12. Fuera de alcance sin autorización

- Sustituir CustomTkinter.
- Rediseñar toda la aplicación.
- Cambiar navegación global o contratos de vistas.
- Cambiar arquitectura de workers.
- Añadir dependencias visuales.
- Modificar servicios o persistencia para resolver un problema puramente visual.
