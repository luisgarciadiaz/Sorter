# Agents Memo

## Arquitectura de Persistencia
Se ha seleccionado **SQLite** como motor de base de datos debido a que es un archivo único, no requiere servidor y es extremadamente rápido para el volumen de datos manejado (mapeo de autores).

### Tabla: `autores`
| Campo | Tipo | Descripción |
| :--- | :--- | :--- |
| `nombre` | TEXT | Clave primaria. Nombre del autor detectado. |
| `categoria` | TEXT | ID de la carpeta destino (01, 02, 03, 04). |
| `fecha_registro` | TIMESTAMP | Fecha en la que se realizó la clasificación por primera vez. |

## Notas de Desarrollo
- La base de datos se inicializa automáticamente si no existe (`init_db`).
- Se utiliza una estrategia de caché de dos niveles:
  1. `autores_conocidos` (Dict en memoria): Para acceso instantáneo durante el loop actual.
  2. `sorter_metadata.sqlite`: Para persistencia entre ejecuciones.
- Evitar el uso de WAL mode si el script se ejecuta en unidades de red con pobre soporte de locking.
