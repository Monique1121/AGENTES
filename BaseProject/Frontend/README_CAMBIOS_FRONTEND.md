# Cambios en el Frontend: visualización 3D del tráfico

Este archivo documenta **cada modificación y cada línea agregada** al frontend
(`BaseProject/Frontend`) para mostrar la simulación de tráfico en 3D.

## Paso 1: conexión al servidor y ciudad en 3D

En este paso se dibuja la ciudad con modelos 3D (calles, edificios, destinos y
semáforos) con iluminación Phong. Los autos con sus ruedas y las luces de los
semáforos van en el siguiente paso.

### Cómo correrlo

1. Backend, en una terminal:
   ```bash
   conda activate tc2008b
   cd BaseProject/TrafficBackend
   python3 city_server.py
   ```
2. Frontend, en otra terminal (la primera vez hay que correr `npm i`):
   ```bash
   cd BaseProject/Frontend
   npm i
   npx vite
   ```
3. Abre http://localhost:5173/. Para mover la cámara se usan las flechas del teclado (los mismos controles de `camera3d.ts`).

### Resumen de archivos

| Archivo | Tipo | Origen |
|---|---|---|
| `libs/obj_loader.ts` | Copiado sin cambios | `Graphics/libs/obj_loader.ts` |
| `assets/models/car-2024-301.obj`, `.mtl` | Copiado sin cambios | `Graphics/assets/models` |
| `assets/models/wheel.obj` | Copiado sin cambios | `Graphics/assets/models` |
| `assets/models/stoplight_1.obj`, `.mtl` | Copiado sin cambios | `Graphics/assets/models` |
| `assets/models/cube_normals.obj` | Copiado sin cambios | `Graphics/assets/models` |
| `assets/models/sphere_flat.obj` | Copiado sin cambios (paso 3) | `Graphics/assets/models` |
| `assets/shaders/vs_phong_traffic.glsl` | Copia + líneas agregadas | `Graphics/11_Lighting/07_phong_activity/vs_phong_activity.glsl` |
| `assets/shaders/fs_phong_traffic.glsl` | Copia + líneas agregadas | `Graphics/11_Lighting/07_phong_activity/fs_phong_activity.glsl` |
| `src/traffic_api.ts` | Nuevo | Basado en `libs/api_connection.ts`. Usa `/getCars` y `/getStats` (endpoints agregados) |
| `src/traffic.ts` | Nuevo | Basado en `src/random_agents.ts` y en `07_phong_activity.ts` (luz con `Light3D` y uniforms de Phong). Paso 2: autos y ruedas |
| `index.html` | Modificado | Ahora carga `src/traffic.ts` en lugar de `src/random_agents.ts` |

Todo sale del repo AGENTES. Los archivos originales del profe (`libs/*`, `src/random_agents.ts`) **no se modificaron**.

### Decisiones importantes

- **Shaders**: son copia de los de la actividad de Phong (`07_phong_activity`). El único cambio
  es que reciben el color de cada vértice (`a_color` → `v_color`), que viene del archivo `.mtl`
  del modelo, y lo multiplican por el color del material en los términos ambiental y difuso.
  Así el semáforo (y luego el auto) se ven con sus colores reales. Las líneas cambiadas están
  marcadas con `// TRAFFIC:`.
- **Cubos sin MTL**: el cubo no tiene archivo `.mtl`, así que se ponen sus colores de vértice en
  blanco (`cube.a_color.data.map(() => 1)`) y el color sale solo del objeto (`u_diffuseColor`).
- **Luz**: una sola luz (el sol) creada con `Light3D` y guardada con `Scene.addLight`, igual que
  en la actividad. Se mandan `u_ambientLight`, `u_diffuseLight`, `u_specularLight`,
  `u_lightWorldPosition` y `u_viewWorldPosition`.
- **Coordenadas**: el servidor manda `x` (columna) y `z` (fila de Mesa, que crece hacia arriba).
  En el mundo 3D se usa `Z = height - 1 - z` para que la ciudad se vea igual que el archivo del mapa.
  Cada celda mide 1 unidad.
- **Matrices de transformación**: cada objeto se dibuja con `World = T · Rz · Ry · Rx · S`
  (función `worldMatrix`), igual que en los ejemplos del curso.
- **`shininess`**: `clone()` de `object3d_multi_shader.ts` no copia `shininess`, así que se asigna
  a cada copia. Sin esto la iluminación sale blanca.

## Paso 2: autos y ruedas con matrices de transformación

Cambios en `src/traffic.ts` (el código completo está más abajo):

- **Modelos**: se cargan `car-2024-301.obj` + `.mtl` (colores del MTL) y `wheel.obj` (sin MTL,
  vértices en blanco y color de objeto gris oscuro). Se importan igual que el semáforo, con `?raw`.
- **Datos del servidor**: en cada step se piden los autos a `/getCars` (posición y dirección).
  Los autos nuevos se crean con `duplicateObject` (un cuerpo y 4 ruedas) y los que ya no vienen
  (llegaron a su destino) se quitan de la escena.
- **Matriz del auto**: `Car = T(posición) · Ry(dirección) · S(0.09)`. El modelo mide ~9.4 unidades
  de largo y su frente apunta a +X. La rotación sale de `CAR_ANGLE`: Right = 0°, Left = 180°,
  Up = 90°, Down = -90°.
- **Matriz de cada rueda** (jerárquica, la rueda es hija del auto):
  `Wheel = Car · T(offset) · Ry(90°) · Rx(giro) · S(1.6, 0.9, 0.9)`.
  - `T(offset)` pone la rueda en su esquina del auto (`WHEEL_OFFSETS`, en unidades del modelo del auto).
  - `Ry(90°)` acuesta el eje de la rueda (eje X del modelo) a lo ancho del auto.
  - `Rx(giro)` hace rodar la rueda sobre su propio eje: `giro -= distancia / radio`.
  - Como se multiplica por `Car`, la rueda se mueve y gira junto con el auto.
- **Movimiento suave** (idea de la actividad A3): entre un step y otro se interpola la posición y
  el ángulo con `t = tiempo desde el último step / ms por step`. Al dar vuelta, el auto gira por
  el camino más corto (`atan2(sin Δ, cos Δ)`).
- **Refactor pequeño**: `prepareObject` ahora llama a `drawWithMatrix`, que recibe una matriz ya
  construida. Así el auto y las ruedas usan la misma función de dibujo que la ciudad.

## Paso 3: luces de los semáforos

El enunciado pide *usar fuentes de iluminación para que se vea en qué color está cada semáforo*.

- **Shaders** (solo se agregaron líneas, marcadas con `// TRAFFIC:`; el cálculo de Phong de la
  actividad con la luz del sol queda igual):
  - `vs_phong_traffic.glsl` manda además la posición del punto en el mundo (`v_worldPosition`).
  - `fs_phong_traffic.glsl` agrega 48 luces puntuales (`u_trafficLightPosition[48]`,
    `u_trafficLightColor[48]`), una por semáforo. Para cada una calcula el término difuso de Phong
    (`max(dot(normal, dirección a la luz), 0)`) multiplicado por una **atenuación**
    `1 / (c + l·d + q·d²)` y por `max(1 - d / rango, 0)`, para que cada semáforo solo ilumine
    su calle (sin el rango, las 48 luces pintaban de rojo toda la ciudad).
  - `u_emissive`: luz propia de una superficie, para el foco encendido.
- **`src/traffic.ts`**:
  - `trafficLightUniforms()`: arma los arreglos con la posición (sobre el semáforo, a 0.6 de altura)
    y el color de cada luz: **verde** si `state` es `true` y **rojo** si es `false`. El estado
    viene de `/getTrafficLights` en cada step.
  - `renderBulbs()`: dibuja una esfera (`sphere_flat.obj`) sobre el foco encendido del modelo del
    semáforo (el verde o el rojo, según su estado). Es hija del semáforo:
    `Foco = Semáforo · T(posición del foco) · S(0.08)`. Es negra y solo se ve su brillo (`u_emissive`).
  - `drawWithMatrix` recibe un parámetro opcional `emissive` (negro por defecto).
- **Tiempos**: los semáforos cambian con el `step()` original del profe (`S` cada 15 steps, `s` cada 7),
  así que a veces todos están en rojo o los dos ejes en verde.

## Cambios en los shaders (contra la actividad de Phong)

Líneas con `+` agregadas, con `-` quitadas.

### `assets/shaders/vs_phong_traffic.glsl`

```diff
@@ -1,6 +1,8 @@
 #version 300 es
 in vec4 a_position;
 in vec3 a_normal;
+// TRAFFIC: color of each vertex (read from the MTL file of the model)
+in vec4 a_color;
 
 // Scene uniforms
 uniform vec3 u_lightWorldPosition;
@@ -14,6 +16,10 @@
 out vec3 v_normal;
 out vec3 v_surfaceToLight;
 out vec3 v_surfaceToView;
+// TRAFFIC: send the vertex color to the fragment shader
+out vec4 v_color;
+// TRAFFIC: position of the surface in the world (for the traffic light lights)
+out vec3 v_worldPosition;
 
 void main() {
     // Transform the position of the vertices
@@ -32,4 +38,10 @@
     //         surface toward the view (camera).
     v_surfaceToLight = u_lightWorldPosition - surfaceWorldPosition;  // PLACEHOLDER: replace me
     v_surfaceToView = u_viewWorldPosition - surfaceWorldPosition;    // PLACEHOLDER: replace me
-}
\ No newline at end of file
+
+    // TRAFFIC: pass the color of the vertex
+    v_color = a_color;
+
+    // TRAFFIC: send the world position of the surface
+    v_worldPosition = surfaceWorldPosition;
+}
```

### `assets/shaders/fs_phong_traffic.glsl`

```diff
@@ -4,7 +4,24 @@
 in vec3 v_normal;
 in vec3 v_surfaceToLight;
 in vec3 v_surfaceToView;
+// TRAFFIC: color of the vertex (from the MTL file, white if the model has none)
+in vec4 v_color;
+// TRAFFIC: world position of the surface
+in vec3 v_worldPosition;
 
+// TRAFFIC: one point light for each traffic light (green or red)
+const int NUM_TRAFFIC_LIGHTS = 48;
+uniform vec3 u_trafficLightPosition[NUM_TRAFFIC_LIGHTS];
+uniform vec4 u_trafficLightColor[NUM_TRAFFIC_LIGHTS];
+// TRAFFIC: attenuation, so each traffic light only lights its surroundings
+uniform float u_constant;
+uniform float u_linear;
+uniform float u_quadratic;
+// TRAFFIC: distance after which a traffic light does not light anymore
+uniform float u_range;
+// TRAFFIC: light emitted by the surface itself (the bulb that is on)
+uniform vec4 u_emissive;
+
 // Scene uniforms (from Light3D)
 uniform vec4 u_ambientLight;
 uniform vec4 u_diffuseLight;
@@ -32,7 +49,7 @@
     //         The light contribution that reaches the surface no matter
     //         its orientation. Combines the material colors with the
     //         light.
-    vec4 ambientColor = u_ambientLight * u_ambientColor;
+    vec4 ambientColor = u_ambientLight * u_ambientColor * v_color;  // TRAFFIC: * v_color
 
     // TODO 2: Diffuse term (Lambert's law)
     //         The light absorbed and re-emitted by the surface, based on
@@ -40,7 +57,7 @@
     //         away from the light contributes nothing (negative values
     //         are not physical).
     float diffuseIntensity = max(dot(normal, surfToLightDirection), 0.0);
-    vec4 diffuseColor = diffuseIntensity * u_diffuseLight * u_diffuseColor;
+    vec4 diffuseColor = diffuseIntensity * u_diffuseLight * u_diffuseColor * v_color;  // TRAFFIC: * v_color
 
     // TODO 3: Reflection vector
     //         The direction in which a ray of light bouncing off this
@@ -63,4 +80,18 @@
     // PLACEHOLDER: replace me (an unlit gray cube is rendered until you do)
     outColor = ambientColor + diffuseColor + specularColor;
 
+    // TRAFFIC: diffuse term of each traffic light, with attenuation
+    for (int i = 0; i < NUM_TRAFFIC_LIGHTS; i++) {
+        vec3 surfToTrafficLight = u_trafficLightPosition[i] - v_worldPosition;
+        float distance = length(surfToTrafficLight);
+        float attenuation = 1.0 / (u_constant + u_linear * distance + u_quadratic * distance * distance);
+        attenuation *= max(1.0 - distance / u_range, 0.0);
+        float trafficDiffuse = max(dot(normal, normalize(surfToTrafficLight)), 0.0);
+        outColor += trafficDiffuse * attenuation * u_trafficLightColor[i] * u_diffuseColor * v_color;
+    }
+
+    // TRAFFIC: the bulb that is on glows with its own color
+    outColor += u_emissive;
+    outColor.a = 1.0;
+
 }
```

## Código completo de los archivos nuevos

### `assets/shaders/vs_phong_traffic.glsl`

```glsl
#version 300 es
in vec4 a_position;
in vec3 a_normal;
// TRAFFIC: color of each vertex (read from the MTL file of the model)
in vec4 a_color;

// Scene uniforms
uniform vec3 u_lightWorldPosition;
uniform vec3 u_viewWorldPosition;

// Model uniforms
uniform mat4 u_world;
uniform mat4 u_worldInverseTransform;
uniform mat4 u_worldViewProjection;

out vec3 v_normal;
out vec3 v_surfaceToLight;
out vec3 v_surfaceToView;
// TRAFFIC: send the vertex color to the fragment shader
out vec4 v_color;
// TRAFFIC: position of the surface in the world (for the traffic light lights)
out vec3 v_worldPosition;

void main() {
    // Transform the position of the vertices
    gl_Position = u_worldViewProjection * a_position;

    // TODO 1: Send the normal transformed by the object's own
    //         transformations (rotation, scale, ...). The untransformed
    //         normal below is only a placeholder so the page still renders.
    v_normal = mat3(u_worldInverseTransform) * a_normal;  // PLACEHOLDER: replace me

    // TODO 2: Send the direction pointing from this point of the
    //         surface toward the light.
    vec3 surfaceWorldPosition = (u_world * a_position).xyz;

    // TODO 3: Send the direction pointing from this point of the
    //         surface toward the view (camera).
    v_surfaceToLight = u_lightWorldPosition - surfaceWorldPosition;  // PLACEHOLDER: replace me
    v_surfaceToView = u_viewWorldPosition - surfaceWorldPosition;    // PLACEHOLDER: replace me

    // TRAFFIC: pass the color of the vertex
    v_color = a_color;

    // TRAFFIC: send the world position of the surface
    v_worldPosition = surfaceWorldPosition;
}
```

### `assets/shaders/fs_phong_traffic.glsl`

```glsl
#version 300 es
precision highp float;

in vec3 v_normal;
in vec3 v_surfaceToLight;
in vec3 v_surfaceToView;
// TRAFFIC: color of the vertex (from the MTL file, white if the model has none)
in vec4 v_color;
// TRAFFIC: world position of the surface
in vec3 v_worldPosition;

// TRAFFIC: one point light for each traffic light (green or red)
const int NUM_TRAFFIC_LIGHTS = 48;
uniform vec3 u_trafficLightPosition[NUM_TRAFFIC_LIGHTS];
uniform vec4 u_trafficLightColor[NUM_TRAFFIC_LIGHTS];
// TRAFFIC: attenuation, so each traffic light only lights its surroundings
uniform float u_constant;
uniform float u_linear;
uniform float u_quadratic;
// TRAFFIC: distance after which a traffic light does not light anymore
uniform float u_range;
// TRAFFIC: light emitted by the surface itself (the bulb that is on)
uniform vec4 u_emissive;

// Scene uniforms (from Light3D)
uniform vec4 u_ambientLight;
uniform vec4 u_diffuseLight;
uniform vec4 u_specularLight;

// Model uniforms (material of the object)
uniform vec4 u_ambientColor;
uniform vec4 u_diffuseColor;
uniform vec4 u_specularColor;
uniform float u_shininess;

out vec4 outColor;

void main() {
    // v_normal must be normalized because the GPU interpolates the
    // per-vertex value for every fragment.
    vec3 normal = normalize(v_normal);

    // Normalize the direction vectors the same way.
    vec3 surfToLightDirection = normalize(v_surfaceToLight);
    vec3 surfToViewDirection = normalize(v_surfaceToView);

    // ------------------------------------------------------------------
    // TODO 1: Ambient term
    //         The light contribution that reaches the surface no matter
    //         its orientation. Combines the material colors with the
    //         light.
    vec4 ambientColor = u_ambientLight * u_ambientColor * v_color;  // TRAFFIC: * v_color

    // TODO 2: Diffuse term (Lambert's law)
    //         The light absorbed and re-emitted by the surface, based on
    //         how directly the normal faces the light. A surface facing
    //         away from the light contributes nothing (negative values
    //         are not physical).
    float diffuseIntensity = max(dot(normal, surfToLightDirection), 0.0);
    vec4 diffuseColor = diffuseIntensity * u_diffuseLight * u_diffuseColor * v_color;  // TRAFFIC: * v_color

    // TODO 3: Reflection vector
    //         The direction in which a ray of light bouncing off this
    //         surface would leave it (see the references in README.md).
    vec3 reflectionVector = 2.0 * dot(normal, surfToLightDirection) * normal - surfToLightDirection;


    // TODO 4: Specular term (Phong reflection)
    //         The light that bounces directly toward the eye: larger
    //         when the view direction is close to the reflection
    //         direction, and sharpened by the material's shininess.
    //         Typically only meaningful when the surface faces the light.
    float specularIntensity = diffuseIntensity > 0.0 ? pow(max(dot(reflectionVector, surfToViewDirection), 0.0), u_shininess) : 0.0;
    vec4 specularColor = specularIntensity * u_specularLight * u_specularColor;


    // TODO 5: Final color
    //         The three terms above are independent contributions of the
    //         same light: combine them into the color of the fragment.
    // PLACEHOLDER: replace me (an unlit gray cube is rendered until you do)
    outColor = ambientColor + diffuseColor + specularColor;

    // TRAFFIC: diffuse term of each traffic light, with attenuation
    for (int i = 0; i < NUM_TRAFFIC_LIGHTS; i++) {
        vec3 surfToTrafficLight = u_trafficLightPosition[i] - v_worldPosition;
        float distance = length(surfToTrafficLight);
        float attenuation = 1.0 / (u_constant + u_linear * distance + u_quadratic * distance * distance);
        attenuation *= max(1.0 - distance / u_range, 0.0);
        float trafficDiffuse = max(dot(normal, normalize(surfToTrafficLight)), 0.0);
        outColor += trafficDiffuse * attenuation * u_trafficLightColor[i] * u_diffuseColor * v_color;
    }

    // TRAFFIC: the bulb that is on glows with its own color
    outColor += u_emissive;
    outColor.a = 1.0;

}
```

### `src/traffic_api.ts`

```ts
/*
 * Functions to connect to the traffic simulation server (Mesa + Flask).
 * Based on libs/api_connection.ts from the base project, adapted to the
 * endpoints of TrafficBackend/city_server.py.
 */

'use strict';

// Define the traffic server URI
const traffic_server_uri = "http://localhost:8585/";

// Data of one agent as sent by the server
export interface AgentInfo {
    id: string;
    x: number;
    y: number;
    z: number;
    direction?: string;   // Roads, traffic lights and cars
    state?: boolean;      // Traffic lights: true = green
}

export interface CityInfo {
    roads: AgentInfo[];
    obstacles: AgentInfo[];
    trafficLights: AgentInfo[];
    destinations: AgentInfo[];
}

export interface Stats {
    step: number;
    running: boolean;
    cars: number;
    spawned: number;
    arrived: number;
    width: number;
    height: number;
}

/*
 * Sends a GET request to an endpoint and returns the JSON response.
 */
async function getJSON(endpoint: string): Promise<any> {
    const response = await fetch(traffic_server_uri + endpoint);
    if (!response.ok) {
        throw new Error(`Error ${response.status} in /${endpoint}`);
    }
    return response.json();
}

/*
 * Initializes the city model. Returns the size of the map.
 */
export async function initTrafficModel(): Promise<{ width: number, height: number }> {
    const response = await fetch(traffic_server_uri + "init", {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ NAgents: 4, width: 36, height: 35 }),
    });
    const result = await response.json();
    console.log(result.message);
    // The size of the map comes from /getStats
    const stats = await getStats();
    return { width: stats.width, height: stats.height };
}

/*
 * Retrieves the static elements of the city: roads, buildings,
 * traffic lights and destinations.
 */
export async function getCity(): Promise<CityInfo> {
    const [roads, obstacles, trafficLights, destinations] = await Promise.all([
        getJSON("getRoads"),
        getJSON("getObstacles"),
        getJSON("getTrafficLights"),
        getJSON("getDestinations"),
    ]);
    return {
        roads: roads.positions,
        obstacles: obstacles.positions,
        trafficLights: trafficLights.positions,
        destinations: destinations.positions,
    };
}

/*
 * Retrieves the traffic lights with their current state.
 */
export async function getTrafficLights(): Promise<AgentInfo[]> {
    return (await getJSON("getTrafficLights")).positions;
}

/*
 * Retrieves the cars with their position and direction.
 */
export async function getCars(): Promise<AgentInfo[]> {
    return (await getJSON("getCars")).positions;
}

/*
 * Advances the simulation one step. Returns false if the simulation ended.
 */
export async function updateModel(): Promise<boolean> {
    const result = await getJSON("update");
    return result.running;
}

/*
 * Retrieves the statistics of the simulation.
 */
export async function getStats(): Promise<Stats> {
    return getJSON("getStats");
}
```

### `src/traffic.ts`

```ts
/*
 * 3D visualization of the traffic simulation (Mesa server in TrafficBackend).
 *
 * Based on src/random_agents.ts (base project) and on the Phong activity
 * Graphics/11_Lighting/07_phong_activity (shaders and use of Light3D).
 *
 * Step 1: draws the city (roads, buildings, destinations and traffic lights)
 * with 3D models and Phong lighting.
 * Step 2: cars and their wheels, moved with transformation matrices.
 * Step 3: a green or red light for every traffic light, and its bulb on.
 *
 * Requires the traffic server running:
 * BaseProject/TrafficBackend/city_server.py
 */

'use strict';

import * as twgl from 'twgl-base.js';
import GUI from 'lil-gui';
import { M4, V3, type Mat4, type Vec3 } from '../libs/3d-lib';
import { Scene } from '../libs/scene_multi_shader.js';
import { type Color } from '../libs/color.ts';
import { Object3DProgram } from '../libs/object3d_multi_shader.ts';
import { Camera3D } from '../libs/camera3d.ts';
import { Light3D } from '../libs/light3d.ts';
import { ObjLoader } from '../libs/obj_loader.ts';

// Functions for the communication with the traffic server
import { type AgentInfo, initTrafficModel, getCity,
         getTrafficLights, getCars, updateModel, getStats } from './traffic_api.ts';

// Phong shaders (based on the Phong activity, 07_phong_activity)
import vsPhongGLSL from '../assets/shaders/vs_phong_traffic.glsl?raw';
import fsPhongGLSL from '../assets/shaders/fs_phong_traffic.glsl?raw';

// 3D models (OBJ + MTL)
import cubeObj from '../assets/models/cube_normals.obj?raw';
import stoplightObj from '../assets/models/stoplight_1.obj?raw';
import stoplightMtl from '../assets/models/stoplight_1.mtl?raw';
import carObj from '../assets/models/car-2024-301.obj?raw';
import carMtl from '../assets/models/car-2024-301.mtl?raw';
import wheelObj from '../assets/models/wheel.obj?raw';
import sphereObj from '../assets/models/sphere_flat.obj?raw';

// Rotation (radians, around Y) so the traffic light faces the cars that
// arrive in each direction. The model faces +Z. In the world, "Up" in the
// map is -Z (the rows of the map file grow towards +Z).
const LIGHT_ROTATION: Record<string, number> = {
    Right: -Math.PI / 2,
    Left: Math.PI / 2,
    Up: 0,
    Down: Math.PI,
};

// ---------------------------------------------------------------- cars
// Rotation (radians, around Y) of the car for each direction. The car model
// is longer along X and its front points to +X. Ry(a) sends +X to
// (cos a, 0, -sin a), so "Up" (world -Z) is +90 degrees.
const CAR_ANGLE: Record<string, number> = {
    Right: 0,
    Left: Math.PI,
    Up: Math.PI / 2,
    Down: -Math.PI / 2,
};

// The car model measures ~9.4 units long; scaled to ~0.85 of a cell
const CAR_SCALE = 0.09;

// Position of each wheel in the coordinates of the car model
// (front/back on X, left/right on Z, height of the axle on Y)
const WHEEL_OFFSETS: [number, number, number][] = [
    [ 2.9, 0.9,  2.0],
    [ 2.9, 0.9, -2.0],
    [-2.6, 0.9,  2.0],
    [-2.6, 0.9, -2.0],
];
// Radius of the wheel in car model units (the wheel model has radius 1)
const WHEEL_RADIUS = 0.9;

// A car in the scene: its body, its 4 wheels and the data to animate it
interface Car3D {
    body: string;                 // Name of the body object in the scene
    wheels: string[];             // Names of the 4 wheel objects
    from: [number, number];       // Position (x, z) at the previous step
    to: [number, number];         // Position (x, z) at the current step
    angleFrom: number;            // Rotation at the previous step
    angleTo: number;              // Rotation at the current step
    current: [number, number];    // Interpolated position drawn this frame
    angle: number;                // Interpolated rotation drawn this frame
    spin: number;                 // Rotation of the wheels around their axle
}

// ------------------------------------------------------- traffic lights
// Center of the green and red bulbs in the coordinates of the stoplight model
// (slightly in front of the lamp so the glowing sphere is visible)
const GREEN_BULB: [number, number, number] = [ 0.092, 1.987, 0.07];
const RED_BULB: [number, number, number] = [-0.148, 1.987, 0.07];
// Color of the light of each state (values above 1 make the light stronger)
const GREEN_LIGHT = [0.0, 2.0, 0.4, 1.0];
const RED_LIGHT = [1.8, 0.0, 0.0, 1.0];
// Height of the point light above the street
const TRAFFIC_LIGHT_HEIGHT = 0.6;

// An object of the city and the template (model) it uses
interface CityObject {
    name: string;
    template: string;
    object: Object3DProgram;
}

class TrafficScene extends Scene {

    settings = {
        updateDelay: 500,      // Milliseconds between simulation steps
        paused: false,
    };


    camera: Camera3D;
    width: number = 0;
    height: number = 0;
    elapsed: number = 0;
    updating: boolean = false;
    running: boolean = true;

    city: CityObject[] = [];
    cars = new Map<string, Car3D>();
    sinceUpdate: number = 0;     // Milliseconds since the cars got new positions
    trafficLights = new Map<string, AgentInfo>();
    stoplights = new Map<string, Object3DProgram>();   // 3D model of each traffic light
    statsElement: HTMLElement | null = document.getElementById('stats');

    constructor(gl: WebGL2RenderingContext) {
        super(gl, {
            phong: { vs: vsPhongGLSL, fs: fsPhongGLSL },
        });

        // Camera looking at the city from above; the target is set in setupCity
        this.camera = new Camera3D(0, 45, 0, 0.9, [0, 0, 10], [0, 0, 0]);
        this.camera.setupControls();

        // The sun: a light high above the city (stored with Scene.addLight)
        this.addLight('sun', new Light3D(
            0,                      // ID
            [10, 40, 5],            // Position
            [0.4, 0.4, 0.4, 1.0],   // Ambient
            [0.9, 0.9, 0.85, 1.0],  // Diffuse
            [0.3, 0.3, 0.3, 1.0],   // Specular
        ));

        // Templates: geometry loaded once and duplicated for every agent
        // The cube has no MTL file, so its vertices are white and the color
        // comes only from the object (u_diffuseColor)
        const cube = new ObjLoader().loadObj(cubeObj);
        cube.a_color.data = cube.a_color.data.map(() => 1);
        this.addObject('road', 'phong', cube, [0.25, 0.25, 0.27, 1]);
        this.addObject('building', 'phong', cube, [0.6, 0.6, 0.65, 1]);
        this.addObject('destination', 'phong', cube, [0.2, 0.5, 0.9, 1]);

        // The traffic light uses the colors of its MTL file (object color white)
        const stoplightLoader = new ObjLoader();
        stoplightLoader.loadMtl(stoplightMtl);
        this.addObject('stoplight', 'phong', stoplightLoader.loadObj(stoplightObj), [1, 1, 1, 1]);

        // Small sphere that glows over the bulb that is on
        const sphere = new ObjLoader().loadObj(sphereObj);
        sphere.a_color.data = sphere.a_color.data.map(() => 1);
        this.addObject('bulb', 'phong', sphere, [0, 0, 0, 1]);  // Black: only its glow is seen

        // The car uses the colors of its MTL file (object color white)
        const carLoader = new ObjLoader();
        carLoader.loadMtl(carMtl);
        this.addObject('car', 'phong', carLoader.loadObj(carObj), [1, 1, 1, 1]);

        // The wheel has no MTL file: white vertices and a dark object color
        const wheel = new ObjLoader().loadObj(wheelObj);
        wheel.a_color.data = wheel.a_color.data.map(() => 1);
        this.addObject('wheel', 'phong', wheel, [0.08, 0.08, 0.08, 1]);
    }

    /*
     * Converts a cell of the grid (x, z from the server) into world coordinates.
     * The z axis is flipped so the city looks like the map file.
     */
    toWorld(agent: AgentInfo): [number, number] {
        return [agent.x, this.height - 1 - agent.z];
    }

    /*
     * Creates a copy of a template for an agent of the city.
     */
    addCityObject(template: string, agent: AgentInfo, color?: Color): Object3DProgram {
        const name = `${template}_${agent.id}`;
        const object = this.duplicateObject(name, template, color);
        // clone() does not copy the shininess, so it is set here
        object.shininess = 30;
        this.city.push({ name, template, object });
        return object;
    }

    /*
     * Creates the 3D objects for all the static agents of the city.
     */
    setupCity(width: number, height: number, roads: AgentInfo[], obstacles: AgentInfo[],
              trafficLights: AgentInfo[], destinations: AgentInfo[]): void {
        this.width = width;
        this.height = height;
        this.camera.target = { x: width / 2, y: 0, z: height / 2 };

        // Roads: flat dark tiles. Traffic light cells are also roads.
        for (const road of [...roads, ...trafficLights]) {
            const [x, z] = this.toWorld(road);
            const tile = this.addCityObject('road', { ...road, id: `r${road.id}` });
            tile.transforms.t = { x, y: -0.05, z };
            tile.transforms.s = { x: 0.5, y: 0.05, z: 0.5 };
        }

        // Buildings: boxes with different heights and shades
        for (const obstacle of obstacles) {
            const [x, z] = this.toWorld(obstacle);
            // Pseudo-random height that does not change between runs
            const h = 0.6 + ((Number(obstacle.id) * 37) % 100) / 100 * 2.0;
            const shade = 0.45 + ((Number(obstacle.id) * 53) % 30) / 100;
            const building = this.addCityObject('building', obstacle, [shade, shade, shade + 0.05, 1]);
            building.transforms.t = { x, y: h / 2, z };
            building.transforms.s = { x: 0.45, y: h / 2, z: 0.45 };
        }

        // Destinations: blue platforms
        for (const destination of destinations) {
            const [x, z] = this.toWorld(destination);
            const pad = this.addCityObject('destination', destination);
            pad.transforms.t = { x, y: 0.05, z };
            pad.transforms.s = { x: 0.45, y: 0.05, z: 0.45 };
        }

        // Traffic lights: OBJ model rotated towards the incoming cars
        for (const light of trafficLights) {
            const [x, z] = this.toWorld(light);
            const stoplight = this.addCityObject('stoplight', light);
            stoplight.transforms.t = { x, y: 0, z };
            stoplight.transforms.s = { x: 0.5, y: 0.5, z: 0.5 };
            stoplight.transforms.rr.y = LIGHT_ROTATION[light.direction ?? 'Up'];
            this.trafficLights.set(light.id, light);
            this.stoplights.set(light.id, stoplight);
            this.duplicateObject(`bulb_${light.id}`, 'bulb');
        }
    }

    /*
     * Builds the world matrix of an object with transformation matrices:
     * World = T * Rz * Ry * Rx * S
     */
    worldMatrix(object: Object3DProgram): Mat4 {
        const v3_tra: Vec3 = object.posArray;
        const v3_sca: Vec3 = object.scaArray;

        let transforms: Mat4 = M4.identity();
        transforms = M4.multiply(M4.scale(v3_sca), transforms);
        transforms = M4.multiply(M4.rotationX(object.transforms.rr.x), transforms);
        transforms = M4.multiply(M4.rotationY(object.transforms.rr.y), transforms);
        transforms = M4.multiply(M4.rotationZ(object.transforms.rr.z), transforms);
        transforms = M4.multiply(M4.translation(v3_tra), transforms);
        return transforms;
    }

    /*
     * Sets the uniforms of an object and draws it.
     */
    prepareObject(cityObject: CityObject, viewProjectionMatrix: Mat4): void {
        const world = this.worldMatrix(cityObject.object);
        this.drawWithMatrix(cityObject.name, world, viewProjectionMatrix);
    }

    /*
     * Draws the object with the given name using an already built world matrix.
     */
    drawWithMatrix(name: string, world: Mat4, viewProjectionMatrix: Mat4,
                   emissive: number[] = [0, 0, 0, 0]): void {
        const object = this.getObject(name);

        const uniforms = {
            u_world: world,
            u_worldViewProjection: M4.multiply(viewProjectionMatrix, world),
            u_worldInverseTransform: M4.transpose(M4.inverse(world)),
            u_ambientColor: object.color,
            u_diffuseColor: object.color,
            u_specularColor: object.color,
            u_shininess: object.shininess,
            u_emissive: emissive,
        };

        this.drawObject(name, uniforms);
    }

    /*
     * Position and color of the point light of every traffic light,
     * green or red according to its state, for the shader.
     */
    trafficLightUniforms() {
        const positions: number[] = [];
        const colors: number[] = [];
        for (const [id, light] of this.trafficLights) {
            const stoplight = this.stoplights.get(id)!;
            positions.push(stoplight.transforms.t.x, TRAFFIC_LIGHT_HEIGHT, stoplight.transforms.t.z);
            colors.push(...(light.state ? GREEN_LIGHT : RED_LIGHT));
        }
        return {
            u_trafficLightPosition: positions,
            u_trafficLightColor: colors,
            u_constant: 1.0,
            u_linear: 0.7,
            u_quadratic: 1.2,
            u_range: 2.5,
        };
    }

    /*
     * Draws the bulb that is on over each traffic light. It is a child of the
     * stoplight model:  Bulb = Stoplight * T(bulb position) * S(size)
     */
    renderBulbs(viewProjectionMatrix: Mat4): void {
        for (const [id, light] of this.trafficLights) {
            const stoplightMatrix = this.worldMatrix(this.stoplights.get(id)!);
            const bulb = light.state ? GREEN_BULB : RED_BULB;
            let bulbMatrix: Mat4 = M4.scale(V3.create(0.08, 0.08, 0.08));
            bulbMatrix = M4.multiply(M4.translation(V3.create(...bulb)), bulbMatrix);
            bulbMatrix = M4.multiply(stoplightMatrix, bulbMatrix);
            const glow = light.state ? [0.1, 1.0, 0.3, 1] : [1.0, 0.1, 0.1, 1];
            this.drawWithMatrix(`bulb_${id}`, bulbMatrix, viewProjectionMatrix, glow);
        }
    }

    /*
     * Receives the new positions of the cars from the server.
     * New cars get a body and 4 wheels; cars that arrived are removed.
     */
    updateCars(carsInfo: AgentInfo[]): void {
        const seen = new Set<string>();

        for (const info of carsInfo) {
            seen.add(info.id);
            const [x, z] = this.toWorld(info);
            const angle = CAR_ANGLE[info.direction ?? 'Right'];
            const car = this.cars.get(info.id);

            if (car === undefined) {
                // New car: duplicate the car and wheel templates
                const body = `car_${info.id}`;
                this.duplicateObject(body, 'car').shininess = 60;
                const wheels = WHEEL_OFFSETS.map((_offset, i) => {
                    const name = `wheel_${info.id}_${i}`;
                    this.duplicateObject(name, 'wheel').shininess = 10;
                    return name;
                });
                this.cars.set(info.id, {
                    body, wheels,
                    from: [x, z], to: [x, z], current: [x, z],
                    angleFrom: angle, angleTo: angle, angle,
                    spin: 0,
                });
            } else {
                // Existing car: animate from where it is drawn now to the new cell
                car.from = [...car.current];
                car.to = [x, z];
                car.angleFrom = car.angle;
                // Turn the shortest way (e.g. from 170 to -170 degrees)
                let delta = angle - car.angle;
                delta = Math.atan2(Math.sin(delta), Math.cos(delta));
                car.angleTo = car.angle + delta;
            }
        }

        // Cars that are no longer in the simulation reached their destination
        for (const id of [...this.cars.keys()]) {
            if (!seen.has(id)) {
                this.cars.delete(id);
            }
        }

        this.sinceUpdate = 0;
    }

    /*
     * Draws every car with transformation matrices:
     *   Car   = T(position) * Ry(direction) * S(scale)
     *   Wheel = Car * T(offset) * Ry(90) * Rx(spin) * S(radius)
     * The wheels are children of the car: they move and turn with it, and
     * also spin around their own axle according to the distance travelled.
     */
    renderCars(viewProjectionMatrix: Mat4, deltaTime: number): void {
        this.sinceUpdate += deltaTime;
        // Fraction of the way between the previous and the current step
        const t = Math.min(1, this.sinceUpdate / this.settings.updateDelay);

        for (const car of this.cars.values()) {
            // Linear interpolation of the position and the rotation
            const x = car.from[0] + (car.to[0] - car.from[0]) * t;
            const z = car.from[1] + (car.to[1] - car.from[1]) * t;
            const distance = Math.hypot(x - car.current[0], z - car.current[1]);
            car.current = [x, z];
            car.angle = car.angleFrom + (car.angleTo - car.angleFrom) * t;

            // The wheels roll: angle = distance / radius (in world units)
            car.spin -= distance / (WHEEL_RADIUS * CAR_SCALE);

            // Matrix of the car
            let carMatrix: Mat4 = M4.identity();
            carMatrix = M4.multiply(M4.scale(V3.create(CAR_SCALE, CAR_SCALE, CAR_SCALE)), carMatrix);
            carMatrix = M4.multiply(M4.rotationY(car.angle), carMatrix);
            carMatrix = M4.multiply(M4.translation(V3.create(x, 0, z)), carMatrix);
            this.drawWithMatrix(car.body, carMatrix, viewProjectionMatrix);

            // Matrix of each wheel, relative to the car
            car.wheels.forEach((wheelName, i) => {
                let wheelMatrix: Mat4 = M4.scale(V3.create(1.6, WHEEL_RADIUS, WHEEL_RADIUS));
                wheelMatrix = M4.multiply(M4.rotationX(car.spin), wheelMatrix);
                wheelMatrix = M4.multiply(M4.rotationY(Math.PI / 2), wheelMatrix);
                wheelMatrix = M4.multiply(M4.translation(V3.create(...WHEEL_OFFSETS[i])), wheelMatrix);
                wheelMatrix = M4.multiply(carMatrix, wheelMatrix);
                this.drawWithMatrix(wheelName, wheelMatrix, viewProjectionMatrix);
            });
        }
    }

    // Function to do the actual display of the scene
    async render(deltaTime: number): Promise<void> {
        const { gl } = this;

        gl.clearColor(0.55, 0.7, 0.85, 1);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.enable(gl.CULL_FACE);
        gl.enable(gl.DEPTH_TEST);

        // Check for camera keys and update the camera position
        this.camera.checkKeys();
        const viewProjectionMatrix = this.camera.setupViewProjection(gl);

        // Scene uniforms, shared by every object (as in the Phong activity)
        const globalUniforms = {
            u_ambientLight: this.getLight('sun').ambient,
            u_diffuseLight: this.getLight('sun').diffuse,
            u_specularLight: this.getLight('sun').specular,
            u_lightWorldPosition: this.getLight('sun').posArray,
            u_viewWorldPosition: this.camera.posArray,
            ...this.trafficLightUniforms(),
        };
        for (const [_name, program] of this.programs) {
            gl.useProgram(program.program);
            twgl.setUniforms(program, globalUniforms);
        }

        for (const cityObject of this.city) {
            this.prepareObject(cityObject, viewProjectionMatrix);
        }
        this.renderCars(viewProjectionMatrix, deltaTime);
        this.renderBulbs(viewProjectionMatrix);

        // Advance the simulation after the elapsed time
        this.elapsed += deltaTime;
        if (this.elapsed >= this.settings.updateDelay && !this.updating
            && !this.settings.paused && this.running) {
            this.elapsed = 0;
            this.updating = true;
            this.step().finally(() => { this.updating = false; });
        }
    }

    /*
     * Advances the simulation one step and reads the new state.
     */
    async step(): Promise<void> {
        try {
            this.running = await updateModel();
            this.updateCars(await getCars());
            for (const light of await getTrafficLights()) {
                this.trafficLights.set(light.id, light);
            }
            const stats = await getStats();
            if (this.statsElement) {
                this.statsElement.textContent =
                    `Step ${stats.step} · Autos: ${stats.cars} · Creados: ${stats.spawned}` +
                    ` · Llegaron: ${stats.arrived}` + (stats.running ? '' : ' · Simulación terminada');
            }
        } catch (error) {
            console.log(error);
        }
    }

    // Setup UI controls
    setupUI() {
        const gui = new GUI();

        const simFolder = gui.addFolder('Simulación:');
        simFolder.add(this.settings, 'updateDelay', 50, 2000).name('ms por step');
        simFolder.add(this.settings, 'paused').name('Pausa');

        const lightFolder = gui.addFolder('Iluminación:');
        lightFolder.addColor(this.getLight('sun'), 'ambient').name('Ambiente');
        lightFolder.addColor(this.getLight('sun'), 'diffuse').name('Sol');
        lightFolder.add(this.getLight('sun').position, 'x', -50, 50).name('Sol x');
        lightFolder.add(this.getLight('sun').position, 'y', 1, 80).name('Sol y');
        lightFolder.add(this.getLight('sun').position, 'z', -50, 50).name('Sol z');
        lightFolder.close();
    }
}

/*
 * Main function to initialize the WebGL context, create the scene, and set up the UI.
 */
async function main(): Promise<number> {
    const canvas = document.querySelector('canvas');
    if (!canvas) {
        throw new Error('No canvas element found in the document');
    }

    const gl = canvas.getContext('webgl2');
    if (!gl) {
        throw new Error('WebGL2 is not supported by this browser');
    }

    const scene = new TrafficScene(gl);

    // Initialize the traffic model and read the city
    const { width, height } = await initTrafficModel();
    const city = await getCity();
    scene.setupCity(width, height, city.roads, city.obstacles,
                    city.trafficLights, city.destinations);
    scene.updateCars(await getCars());

    scene.setupUI();
    scene.draw(0);

    return 0;
}

main()
```

## Cambios en archivos existentes

### `index.html`

Líneas con `+` agregadas y con `-` quitadas:

```diff
@@ -1,15 +1,17 @@
 <!DOCTYPE html>
 <html>
     <head>
-        <title>Random Agents</title>
+        <meta charset="utf-8">
+        <title>Traffic Simulation</title>
         <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
         <link rel="stylesheet" href="./css/styles.css">
-        <script defer type="module" src="src/random_agents.ts"></script>
+        <script defer type="module" src="src/traffic.ts"></script>
     </head>
 
     <body>
         <div id='headerContainer'>
-            <h1>Random Agents</h1>
+            <h1>Simulación de tráfico</h1>
+            <p id="stats">Conectando con el servidor...</p>
         </div>
         <canvas id="canvas"></canvas>
     </body>
```
