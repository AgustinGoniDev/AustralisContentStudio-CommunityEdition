# Crear el cliente OAuth de Google Cloud

El estudio habla con YouTube en nombre de la persona con un cliente OAuth **suyo**, creado en su
cuenta de Google Cloud. Es gratis y se hace una vez. Guiala de a un paso: esperá que confirme cada
uno antes de pasar al siguiente.

Los nombres de los menús de la consola cambian con el tiempo. Si uno no aparece donde dice acá, la
barra de búsqueda de arriba de la consola lo encuentra por su nombre.

## 1. Entrar a la consola

`https://console.cloud.google.com`, con la cuenta de Google que administra el canal de YouTube. Si es
la primera vez, Google pide aceptar los términos.

## 2. Crear un proyecto

Arriba, el selector de proyectos → «Proyecto nuevo». Un nombre que reconozca, por ejemplo
`estudio-de-contenido`. Crear, y dejarlo seleccionado.

## 3. Habilitar las dos APIs

Menú → «APIs y servicios» → «Biblioteca». Buscar y habilitar, una por una:

- **YouTube Data API v3** (el canal, los videos, las descripciones y los comentarios).
- **YouTube Analytics API** (las métricas).

## 4. La pantalla de consentimiento

Menú → «APIs y servicios» → «Pantalla de consentimiento de OAuth» (en las versiones nuevas de la
consola se llama «Google Auth Platform» y pide «Comenzar»).

- **Tipo de usuario:** externo.
- **Nombre de la app:** cualquiera que reconozca (es lo que va a ver al autorizar).
- **Correo de asistencia y del desarrollador:** el suyo.
- Los permisos (scopes) no hace falta cargarlos acá: los pide el script al autorizar.

## 5. Usuarios de prueba, o publicar la app

Mientras la app está **en prueba**, solo pueden autorizarla las cuentas cargadas como usuarios de
prueba. En «Público» (o «Usuarios de prueba»), agregar la cuenta de Google del canal.

Con la app en prueba, **Google vence la autorización a los siete días** y hay que volver a correr
`setup-auth.js`. Para que no venza, se puede pasar la app a **producción** desde la misma pantalla
(«Publicar app»). Para uso propio no hace falta que Google la verifique: al autorizar va a aparecer
el aviso «Google no verificó esta app», y se sigue con «Configuración avanzada» → «Ir a …». Que lo
decida la persona: es su cuenta.

## 6. Crear el cliente

Menú → «APIs y servicios» → «Credenciales» → «Crear credenciales» → «ID de cliente de OAuth».

- **Tipo de aplicación: «App de escritorio».** Con una app de escritorio, Google acepta el regreso a
  cualquier puerto de `localhost` y no hay que registrar ninguna dirección.
- **Nombre:** cualquiera.

Al crear, Google muestra el **ID de cliente** y el **secreto del cliente**.

## 7. Pegar las claves

Con `python tools/setup/connections.py abrir`, que pegue el ID en `YOUTUBE_CLIENT_ID` y el secreto en
`YOUTUBE_CLIENT_SECRET`, y guarde. **En el editor, no en el chat.**

Si descargó el JSON del cliente, que no lo deje adentro del repositorio: tiene el secreto.

Después se vuelve al paso 3 del bloque YouTube de `conectar`: la autorización.
