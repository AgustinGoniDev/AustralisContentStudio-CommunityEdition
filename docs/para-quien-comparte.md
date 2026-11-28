# Para quien comparte el estudio

Si le pasás el estudio a otra persona invitándola a tu repositorio privado de GitHub, hay un riesgo
que conviene cerrar antes de mandarle [`bienvenida.md`](bienvenida.md).

## El riesgo

En un repositorio de una **cuenta personal**, todo colaborador invitado tiene **permiso de
escritura**. GitHub no ofrece solo lectura en ese caso: «Collaborators can't have read-only access to
repositories owned by a personal account»
([permisos de un repositorio personal](https://docs.github.com/en/account-and-profile/reference/permission-levels-for-a-personal-account-repository)).

Eso quiere decir que la persona puede, sin querer:

- empujar su marca y su trabajo a tu repositorio desde su copia, antes de que el arranque corra;
- editar o borrar archivos desde la web de GitHub, que no pasa por el estudio.

## Lo que hace el estudio

En cuanto la persona escribe «empecemos», el arranque corre `python tools/setup/github.py upstream`:

- renombra `origin` (tu repositorio) a `upstream`, de donde se siguen trayendo las actualizaciones;
- le pone a `upstream` una dirección de push que no existe, así un `git push` ahí falla;
- `github.py push` se niega a empujar si `origin` es tu repositorio;
- su trabajo va a un repositorio privado de su propia cuenta, que crea el arranque si quiere.

Eso cubre la copia local desde el primer minuto. **No cubre la web de GitHub ni el rato entre que
clona y abre el estudio**: para eso está el permiso.

## La mitigación más simple

**Pasá el repositorio a una organización de GitHub e invitá a la persona con el rol Read.** En los
repositorios de una organización, Read permite clonar y traer cambios, y no permite empujar
([roles de una organización](https://docs.github.com/en/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/repository-roles-for-an-organization)).
Las organizaciones gratuitas alcanzan. Con eso:

- la persona clona con GitHub Desktop y recibe las actualizaciones por `upstream`, como siempre;
- no puede cambiar tu repositorio por ningún camino.

Los pasos están en la documentación de GitHub:
[transferir un repositorio](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository)
a la organización, y después sumar a la persona como colaboradora externa con el rol Read. GitHub
redirige el link viejo al nuevo, y el estudio reconoce el repositorio por el nombre del proyecto
(`TEMPLATE_REPO` de `tools/setup/github.py`; conviene actualizarlo si cambia el dueño).

## Si preferís no mover el repositorio

| Opción | Qué pasa |
|---|---|
| **Sacarle el acceso apenas clona** (en el repositorio: Settings → Collaborators) | Cierra el riesgo. Las actualizaciones por `upstream` dejan de bajar hasta que la vuelvas a invitar; podés invitarla en cada versión nueva y sacarla después |
| **Mandarle un ZIP** (botón **Code** → **Download ZIP** en tu repositorio) | Nunca tiene acceso. El arranque convierte la copia en un repositorio con `upstream` apuntando al tuyo; sin acceso, las actualizaciones se las mandás vos, en otro ZIP |
| **Dejarla con escritura** | Solo si confiás en que no va a tocar nada antes del arranque y nunca va a editar desde la web |

## Antes de compartir

- `docs/bienvenida.md` trae un marcador, `<link del repositorio>`, para el link de tu repositorio.
- El estudio no trae ninguna clave ni dato tuyo: `.env` no se versiona y `brand/` viaja con las
  plantillas vacías. Si personalizaste tu copia, compartí la de partida, no la tuya.
