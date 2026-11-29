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
| `assets/shaders/vs_phong_traffic.glsl` | Copia con 3 cambios | `Graphics/11_Lighting/07_phong_activity/vs_phong_activity.glsl` |
| `assets/shaders/fs_phong_traffic.glsl` | Copia con 3 cambios | `Graphics/11_Lighting/07_phong_activity/fs_phong_activity.glsl` |
| `src/traffic_api.ts` | Nuevo | Basado en `libs/api_connection.ts`. Usa `/getCars` y `/getStats` (endpoints agregados) |
| `src/traffic.ts` | Nuevo | Basado en `src/random_agents.ts` y en `07_phong_activity.ts` (luz con `Light3D` y uniforms de Phong) |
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
@@ -14,6 +16,8 @@
 out vec3 v_normal;
 out vec3 v_surfaceToLight;
 out vec3 v_surfaceToView;
+// TRAFFIC: send the vertex color to the fragment shader
+out vec4 v_color;
 
 void main() {
     // Transform the position of the vertices
@@ -32,4 +36,7 @@
     //         surface toward the view (camera).
     v_surfaceToLight = u_lightWorldPosition - surfaceWorldPosition;  // PLACEHOLDER: replace me
     v_surfaceToView = u_viewWorldPosition - surfaceWorldPosition;    // PLACEHOLDER: replace me
-}
\ No newline at end of file
+
+    // TRAFFIC: pass the color of the vertex
+    v_color = a_color;
+}
```

### `assets/shaders/fs_phong_traffic.glsl`

```diff
@@ -4,6 +4,8 @@
 in vec3 v_normal;
 in vec3 v_surfaceToLight;
 in vec3 v_surfaceToView;
+// TRAFFIC: color of the vertex (from the MTL file, white if the model has none)
+in vec4 v_color;
 
 // Scene uniforms (from Light3D)
 uniform vec4 u_ambientLight;
@@ -32,7 +34,7 @@
     //         The light contribution that reaches the surface no matter
     //         its orientation. Combines the material colors with the
     //         light.
-    vec4 ambientColor = u_ambientLight * u_ambientColor;
+    vec4 ambientColor = u_ambientLight * u_ambientColor * v_color;  // TRAFFIC: * v_color
 
     // TODO 2: Diffuse term (Lambert's law)
     //         The light absorbed and re-emitted by the surface, based on
@@ -40,7 +42,7 @@
     //         away from the light contributes nothing (negative values
     //         are not physical).
     float diffuseIntensity = max(dot(normal, surfToLightDirection), 0.0);
-    vec4 diffuseColor = diffuseIntensity * u_diffuseLight * u_diffuseColor;
+    vec4 diffuseColor = diffuseIntensity * u_diffuseLight * u_diffuseColor * v_color;  // TRAFFIC: * v_color
 
     // TODO 3: Reflection vector
     //         The direction in which a ray of light bouncing off this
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
 * with 3D models and Phong lighting. Cars and traffic light lights come next.
 *
 * Requires the traffic server running:
 * BaseProject/TrafficBackend/city_server.py
 */

'use strict';

import * as twgl from 'twgl-base.js';
import GUI from 'lil-gui';
import { M4, type Mat4, type Vec3 } from '../libs/3d-lib';
import { Scene } from '../libs/scene_multi_shader.js';
import { type Color } from '../libs/color.ts';
import { Object3DProgram } from '../libs/object3d_multi_shader.ts';
import { Camera3D } from '../libs/camera3d.ts';
import { Light3D } from '../libs/light3d.ts';
import { ObjLoader } from '../libs/obj_loader.ts';

// Functions for the communication with the traffic server
import { type AgentInfo, initTrafficModel, getCity,
         getTrafficLights, updateModel, getStats } from './traffic_api.ts';

// Phong shaders (based on the Phong activity, 07_phong_activity)
import vsPhongGLSL from '../assets/shaders/vs_phong_traffic.glsl?raw';
import fsPhongGLSL from '../assets/shaders/fs_phong_traffic.glsl?raw';

// 3D models (OBJ + MTL)
import cubeObj from '../assets/models/cube_normals.obj?raw';
import stoplightObj from '../assets/models/stoplight_1.obj?raw';
import stoplightMtl from '../assets/models/stoplight_1.mtl?raw';

// Rotation (radians, around Y) so the traffic light faces the cars that
// arrive in each direction. The model faces +Z. In the world, "Up" in the
// map is -Z (the rows of the map file grow towards +Z).
const LIGHT_ROTATION: Record<string, number> = {
    Right: -Math.PI / 2,
    Left: Math.PI / 2,
    Up: 0,
    Down: Math.PI,
};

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
    trafficLights = new Map<string, AgentInfo>();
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
        const { object } = cityObject;
        const world = this.worldMatrix(object);

        const uniforms = {
            u_world: world,
            u_worldViewProjection: M4.multiply(viewProjectionMatrix, world),
            u_worldInverseTransform: M4.transpose(M4.inverse(world)),
            u_ambientColor: object.color,
            u_diffuseColor: object.color,
            u_specularColor: object.color,
            u_shininess: object.shininess,
        };

        this.drawObject(cityObject.name, uniforms);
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
        };
        for (const [_name, program] of this.programs) {
            gl.useProgram(program.program);
            twgl.setUniforms(program, globalUniforms);
        }

        for (const cityObject of this.city) {
            this.prepareObject(cityObject, viewProjectionMatrix);
        }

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
