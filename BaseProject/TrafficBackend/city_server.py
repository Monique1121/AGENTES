# TC2008B. Sistemas Multiagentes y Gráficas Computacionales
# Python flask server to interact with webGL.
# Octavio Navarro. 2024

import requests
import json
import os
from flask import Flask, request, jsonify
from flask_cors  import CORS, cross_origin
from traffic_base.agent import *
from traffic_base.model import CityModel

# Size of the board:
trucks_per_route = [1, 1, 1]
number_agents = 10
width = 28
height = 28
cityModel = None
currentStep = 0

# ---------------------------------------------------------------- concurso
# Datos que da el profe (cambiar en el salón)
CONTEST_URL = "http://10.49.12.56:5000/api/"
ENDPOINT = "attempt"
YEAR = 2026
CLASSROOM = 322
TEAM_NAME = "Peceros"
SEND_EVERY = 20     # cada cuántos steps se mandan los datos


def send_attempt(model):
    """Manda al servidor del concurso cuántos autos circulan, llegaron y se generaron."""
    data = {
        "year": YEAR,
        "classroom": CLASSROOM,
        "name": TEAM_NAME,
        "current_cars": len(model.agents_by_type.get(Car, [])),
        "total_arrived": model.arrived,
        "total_spawned": model.spawned,
    }
    headers = {"Content-Type": "application/json"}
    try:
        response = requests.post(CONTEST_URL + ENDPOINT, data=json.dumps(data), headers=headers, timeout=2)
        print("Concurso:", response.status_code, response.text)
    except Exception as e:
        # Si el servidor del concurso no responde, la simulación sigue igual
        print("No se pudo mandar al concurso:", e)

# This application will be used to interact with WebGL
app = Flask("Traffic example")
cors = CORS(app, origins=["http://localhost"])


# This route will be used to send the parameters of the simulation to the server.
# The servers expects a POST request with the parameters in a.json.
@app.route("/init", methods=["GET", "POST"])
@cross_origin()
def initModel():
    global currentStep, cityModel, number_agents, width, height, trucks_per_route

    if request.method == "POST":
        try:
            number_agents = int(request.json.get("NAgents"))
            width = int(request.json.get("width"))
            height = int(request.json.get("height"))
            trucks_per_route = request.json.get("trucks", [1, 1, 1])
            currentStep = 0

        except Exception as e:
            print(e)
            return jsonify({"message": "Error initializing the model"}), 500

    print(f"Model parameters:{number_agents, width, height}, trucks_per_route:{trucks_per_route}")

    # Create the model using the parameters sent by the application
    cityModel = CityModel(number_agents, trucks_per_route=trucks_per_route)

    # Return a message to saying that the model was created successfully
    return jsonify(
        {"message": f"Parameters recieved, model initiated.\nSize: {width}x{height}"}
    )


# This route will be used to get the positions of the agents
@app.route("/getAgents", methods=["GET"])
@cross_origin()
def getAgents():
    global cityModel

    if request.method == "GET":
        # Get the positions of the agents and return them to WebGL in JSON.json.t.
        # Note that the positions are sent as a list of dictionaries, where each dictionary has the id and position of an agent.
        # The y coordinate is set to 1, since the agents are in a 3D world. The z coordinate corresponds to the row (y coordinate) of the grid in mesa.
        try:
            agentCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Car) for obj in cell.agents)
            ).cells
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in agentCells
                for agent in cell.agents
                if isinstance(agent, Car)
            ]
            # print(f"AGENTS: {agents}")

            agentPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1]}
                for (coordinate, a) in agents
            ]
            # print(f"AGENT POSITIONS: {agentPositions}")

            return jsonify({"positions": agentPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with the agent positions"}), 500


# This route will be used to get the positions of the obstacles
@app.route("/getObstacles", methods=["GET"])
@cross_origin()
def getObstacles():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the obstacles and return them to WebGL in JSON.json.t.
            # Same as before, the positions are sent as a list of dictionaries, where each dictionary has the id and position of an obstacle.

            obstacleCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Obstacle) for obj in cell.agents)
            )
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in obstacleCells
                for agent in cell.agents
                if isinstance(agent, Obstacle)
            ]
            # print(f"AGENTS: {agents}")

            obstaclePositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1]}
                for (coordinate, a) in agents
            ]
            # print(f"OBSTACLE POSITIONS: {obstaclePositions}")

            return jsonify({"positions": obstaclePositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with obstacle positions"}), 500

# This route will be used to get the positions of the roads
@app.route("/getRoads", methods=["GET"])
@cross_origin()
def getRoads():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the roads and return them to WebGL in JSON.json.t.

            roadCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Road) for obj in cell.agents)
            )

            agents = [
                (cell.coordinate, agent)
                for cell in roadCells
                for agent in cell.agents
                if isinstance(agent, Road)
            ]

            roadPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1], "direction": a.direction}
                for (coordinate, a) in agents
            ]

            return jsonify({"positions": roadPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with road positions"}), 500


# This route will be used to get the traffic lights, their direction and state
@app.route("/getTrafficLights", methods=["GET"])
@cross_origin()
def getTrafficLights():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the traffic lights and return them to WebGL in JSON.json.t.

            lightCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Traffic_Light) for obj in cell.agents)
            )

            agents = [
                (cell.coordinate, agent)
                for cell in lightCells
                for agent in cell.agents
                if isinstance(agent, Traffic_Light)
            ]

            lightPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1], "direction": a.direction, "state": a.state}
                for (coordinate, a) in agents
            ]

            return jsonify({"positions": lightPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with traffic light positions"}), 500

# This route will be used to get the destinations
@app.route("/getDestinations", methods=["GET"])
@cross_origin()
def getDestinations():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the destinations and return them to WebGL in JSON.json.t.

            destinationCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Destination) for obj in cell.agents)
            )

            agents = [
                (cell.coordinate, agent)
                for cell in destinationCells
                for agent in cell.agents
                if isinstance(agent, Destination)
            ]

            destinationPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1]}
                for (coordinate, a) in agents
            ]

            return jsonify({"positions": destinationPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with destination positions"}), 500

# This route will be used to get the cars and their direction
@app.route("/getCars", methods=["GET"])
@cross_origin()
def getCars():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the cars and return them to WebGL in JSON.json.t.

            carCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Car) and not isinstance(obj, Truck) for obj in cell.agents)
            )

            agents = [
                (cell.coordinate, agent)
                for cell in carCells
                for agent in cell.agents
                if isinstance(agent, Car) and not isinstance(agent, Truck)
            ]

            carPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1], "direction": a.direction}
                for (coordinate, a) in agents
            ]

            return jsonify({"positions": carPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with car positions"}), 500

# This route will be used to get the trucks and their direction
@app.route("/getTrucks", methods=["GET"])
@cross_origin()
def getTrucks():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the trucks and return them to WebGL in JSON.json.t.

            truckCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Truck) for obj in cell.agents)
            )

            agents = [
                (cell.coordinate, agent)
                for cell in truckCells
                for agent in cell.agents
                if isinstance(agent, Truck)
            ]

            truckPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1], "direction": a.direction, "route" : a.route_number}
                for (coordinate, a) in agents
            ]

            return jsonify({"positions": truckPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with truck positions"}), 500

# This route will be used to update the model
@app.route("/update", methods=["GET"])
@cross_origin()
def updateModel():
    global currentStep, cityModel
    if request.method == "GET":
        try:
            # Update the model and return a message to WebGL saying that the model was updated successfully
            cityModel.step()
            currentStep += 1
            # Mandar los datos al concurso cada SEND_EVERY steps y cuando termina
            if currentStep % SEND_EVERY == 0 or not cityModel.running:
                send_attempt(cityModel)
            return jsonify(
                {
                    "message": f"Model updated to step {currentStep}.",
                    "currentStep": currentStep,
                    "running": cityModel.running,
                }
            )
        except Exception as e:
            print(e)
            return jsonify({"message": "Error during step."}), 500

# This route will be used to get the statistics of the simulation
@app.route("/getStats", methods=["GET"])
@cross_origin()
def getStats():
    global cityModel, currentStep

    if request.method == "GET":
        try:
            return jsonify(
                {
                    "step": currentStep,
                    "running": cityModel.running,
                    "cars": len(cityModel.agents_by_type.get(Car, [])),
                    "spawned": cityModel.spawned,
                    "arrived": cityModel.arrived,
                    "width": cityModel.width,
                    "height": cityModel.height,
                }
            )
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with the statistics"}), 500


if __name__ == "__main__":
    # Run the flask server in port 8585
    host = os.environ.get("FLASK_HOST", "localhost")
    port = int(os.environ.get("FLASK_PORT", "8585"))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() in ("1", "true", "yes")
    app.run(host=host, port=port, debug=debug)
