# 🚆 OpenRailsNSW

**An independent live Sydney rail tracking project.**

OpenRailsNSW is a web-based railway tracking platform that displays live Sydney Trains vehicle positions on an interactive map.

🌐 **Live website:** https://krsrv.tail416182.ts.net/

## Features

- Live Sydney Trains vehicle positions
- Interactive map powered by Leaflet
- Vehicle information and tracking
- Train set and carriage information where available
- Train filtering by fleet and category
- Live feed status and refresh information
- Public API for accessing vehicle data

## Technology

- Python
- Flask
- Gunicorn
- JavaScript
- Leaflet
- OpenStreetMap
- Transport for NSW GTFS Realtime

## API

OpenRailsNSW provides several endpoints:

| Endpoint | Description |
|---|---|
| `/api/vehicles` | Live vehicle positions |
| `/api/status` | Feed status |
| `/api/info` | Project information |

See [API.md](API.md) for documentation.

## Contributing

Contributions are welcome!

1. Fork this repository.
2. Create a new branch.
3. Make your changes.
4. Submit a Pull Request.

See [CONTRIBUTING.md](CONTRIBUTING.md) for details.

## Project Documentation

- [API Documentation](API.md)
- [Contribution Guidelines](CONTRIBUTING.md)
- [AI Project Information](llms.txt)

## Data Source

Live railway information is sourced from Transport for NSW GTFS Realtime services.

OpenRailsNSW is an independent project and is not affiliated with Transport for NSW.

## Licence

Check the repository's licence file for permitted use and redistribution.



<sup><sub>yes this is vibe coded lmao</sub></sup>
