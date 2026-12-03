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
    route?: number;       // Trucks: route number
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
export async function initTrafficModel(trucks: number[] = [1, 1, 1]): Promise<{ width: number, height: number }> {
    const response = await fetch(traffic_server_uri + "init", {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ NAgents: 4, width: 36, height: 35, trucks: trucks}),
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
 * Retrieves the trucks with their position and direction.
 */
export async function getTrucks(): Promise<AgentInfo[]> {
    return (await getJSON("getTrucks")).positions;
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
