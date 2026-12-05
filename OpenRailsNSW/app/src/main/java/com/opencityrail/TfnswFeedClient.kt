package com.opencityrail

import com.google.transit.realtime.GtfsRealtime.FeedMessage
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.util.concurrent.TimeUnit

/** One vehicle position supplied by the Sydney Trains GTFS-Realtime feed. */
data class TrackedVehicle(
    val vehicleId: String,
    val tripId: String,
    val routeId: String,
    val latitude: Double,
    val longitude: Double,
    val timestampSeconds: Long
) {
    val serviceCode: String
        get() = when {
            tripId.startsWith("NonTimetabled") -> "Non-timetabled"
            tripId.isBlank() -> "Unknown service"
            else -> tripId.substringBefore('.')
        }
}

class TfnswFeedClient(private val apiKey: String) {
    private val httpClient = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .callTimeout(25, TimeUnit.SECONDS)
        .build()

    fun fetchVehicles(): List<TrackedVehicle> {
        if (apiKey.isBlank()) {
            throw IllegalStateException(
                "TfNSW API key missing. Add TFNSW_API_KEY to local.properties."
            )
        }

        val request = Request.Builder()
            .url(VEHICLE_POSITIONS_URL)
            .header("Authorization", "apikey $apiKey")
            .header("Accept", "application/x-protobuf")
            .header("User-Agent", "OpenRailsNSW/0.1 (Android)")
            .get()
            .build()

        httpClient.newCall(request).execute().use { response ->
            if (!response.isSuccessful) {
                throw IOException("TfNSW returned HTTP ${response.code}")
            }

            val bytes = response.body?.bytes()
                ?: throw IOException("TfNSW returned an empty response")
            val feed = FeedMessage.parseFrom(bytes)
            val vehicles = ArrayList<TrackedVehicle>()

            for (entity in feed.entityList) {
                if (!entity.hasVehicle()) continue

                val vehiclePosition = entity.vehicle
                if (!vehiclePosition.hasPosition()) continue

                val position = vehiclePosition.position
                val latitude = position.latitude.toDouble()
                val longitude = position.longitude.toDouble()

                if (!latitude.isFinite() || !longitude.isFinite()) continue
                if (latitude !in -90.0..90.0 || longitude !in -180.0..180.0) continue

                val vehicleId = if (vehiclePosition.hasVehicle()) {
                    vehiclePosition.vehicle.id.ifBlank { "Unknown" }
                } else {
                    "Unknown"
                }

                val tripId = if (vehiclePosition.hasTrip()) {
                    vehiclePosition.trip.tripId
                } else {
                    ""
                }

                val routeId = if (vehiclePosition.hasTrip() && vehiclePosition.trip.hasRouteId()) {
                    vehiclePosition.trip.routeId
                } else {
                    ""
                }

                val timestamp = if (vehiclePosition.hasTimestamp()) {
                    vehiclePosition.timestamp
                } else {
                    0L
                }

                vehicles += TrackedVehicle(
                    vehicleId = vehicleId,
                    tripId = tripId,
                    routeId = routeId,
                    latitude = latitude,
                    longitude = longitude,
                    timestampSeconds = timestamp
                )
            }

            return vehicles
        }
    }

    companion object {
        const val VEHICLE_POSITIONS_URL =
            "https://api.transport.nsw.gov.au/v2/gtfs/vehiclepos/sydneytrains"
    }
}
