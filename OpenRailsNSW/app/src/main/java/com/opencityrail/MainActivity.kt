package com.opencityrail

import android.app.Activity
import android.app.AlertDialog
import android.graphics.Color
import android.graphics.PointF
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import okhttp3.OkHttpClient
import org.maplibre.android.MapLibre
import org.maplibre.android.camera.CameraPosition
import org.maplibre.android.geometry.LatLng
import org.maplibre.android.maps.MapLibreMap
import org.maplibre.android.maps.MapView
import org.maplibre.android.maps.Style
import org.maplibre.android.module.http.HttpRequestUtil
import org.maplibre.android.style.layers.CircleLayer
import org.maplibre.android.style.layers.PropertyFactory.circleColor
import org.maplibre.android.style.layers.PropertyFactory.circleOpacity
import org.maplibre.android.style.layers.PropertyFactory.circleRadius
import org.maplibre.android.style.layers.PropertyFactory.circleStrokeColor
import org.maplibre.android.style.layers.PropertyFactory.circleStrokeWidth
import org.maplibre.android.style.sources.GeoJsonSource
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors

class MainActivity : Activity() {

    private lateinit var mapView: MapView
    private lateinit var statusText: TextView
    private lateinit var detailsText: TextView
    private lateinit var feedClient: TfnswFeedClient
    private lateinit var worker: ExecutorService

    private val mainHandler = Handler(Looper.getMainLooper())
    private var mapLibreMap: MapLibreMap? = null
    private var trainSource: GeoJsonSource? = null
    private var mapReady = false
    private var screenActive = false
    private var requestInFlight = false
    private var latestVehicles: List<TrackedVehicle> = emptyList()

    private val refreshRunnable = object : Runnable {
        override fun run() {
            if (screenActive && mapReady) refreshVehicles()
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        feedClient = TfnswFeedClient(BuildConfig.TFNSW_API_KEY)
        worker = Executors.newSingleThreadExecutor()

        // Identify requests made by this app to the public OpenStreetMap tile server.
        val mapHttpClient = OkHttpClient.Builder()
            .addInterceptor { chain ->
                val request = chain.request().newBuilder()
                    .header("User-Agent", "OpenRailsNSW/0.1 (Android)")
                    .build()
                chain.proceed(request)
            }
            .build()
        HttpRequestUtil.setOkHttpClient(mapHttpClient)

        MapLibre.getInstance(this)
        buildScreen(savedInstanceState)
    }

    private fun buildScreen(savedInstanceState: Bundle?) {
        val root = FrameLayout(this)
        root.setBackgroundColor(Color.rgb(238, 242, 246))

        mapView = MapView(this)
        mapView.onCreate(savedInstanceState)
        root.addView(
            mapView,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        )

        val topPanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(16), dp(12), dp(16), dp(12))
            background = roundedBackground(Color.WHITE, 18)
            elevation = dp(5).toFloat()
        }

        val title = TextView(this).apply {
            text = "OPENRAILS NSW"
            textSize = 13f
            setTextColor(Color.rgb(31, 41, 55))
            typeface = Typeface.create("sans-serif", Typeface.BOLD)
            letterSpacing = 0.08f
        }
        statusText = TextView(this).apply {
            text = "Connecting to Sydney Trains…"
            textSize = 12f
            setTextColor(Color.rgb(75, 85, 99))
            setPadding(0, dp(4), 0, 0)
        }
        topPanel.addView(title)
        topPanel.addView(statusText)

        val topParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT,
            FrameLayout.LayoutParams.WRAP_CONTENT,
            Gravity.TOP or Gravity.START
        ).apply {
            setMargins(dp(14), dp(14), dp(14), 0)
        }
        root.addView(topPanel, topParams)

        detailsText = TextView(this).apply {
            text = "LIVE TRAIN TRACKING\nTap a train marker to inspect its service."
            textSize = 13f
            setTextColor(Color.rgb(31, 41, 55))
            setPadding(dp(15), dp(12), dp(15), dp(12))
            background = roundedBackground(Color.WHITE, 16)
            elevation = dp(5).toFloat()
        }
        val detailsParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT,
            FrameLayout.LayoutParams.WRAP_CONTENT,
            Gravity.BOTTOM or Gravity.START
        ).apply {
            setMargins(dp(14), 0, dp(14), dp(20))
        }
        root.addView(detailsText, detailsParams)

        val attribution = TextView(this).apply {
            text = "© OpenStreetMap contributors"
            textSize = 10f
            setTextColor(Color.rgb(55, 65, 81))
            setPadding(dp(7), dp(4), dp(7), dp(4))
            background = roundedBackground(Color.WHITE, 8)
            elevation = dp(3).toFloat()
            setOnClickListener {
                val intent = android.content.Intent(
                    android.content.Intent.ACTION_VIEW,
                    android.net.Uri.parse("https://www.openstreetmap.org/copyright")
                )
                startActivity(intent)
            }
        }
        val attributionParams = FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.WRAP_CONTENT,
            FrameLayout.LayoutParams.WRAP_CONTENT,
            Gravity.BOTTOM or Gravity.END
        ).apply {
            setMargins(dp(8), 0, dp(8), dp(22))
        }
        root.addView(attribution, attributionParams)

        setContentView(root)

        mapView.getMapAsync { map ->
            mapLibreMap = map
            map.cameraPosition = CameraPosition.Builder()
                .target(LatLng(-33.8715, 151.0945)) // Strathfield
                .zoom(10.2)
                .build()

            map.setStyle(Style.Builder().fromJson(OSM_STYLE_JSON)) { style ->
                val source = GeoJsonSource(TRAIN_SOURCE_ID, EMPTY_FEATURE_COLLECTION)
                style.addSource(source)
                style.addLayer(
                    CircleLayer(TRAIN_LAYER_ID, TRAIN_SOURCE_ID).withProperties(
                        circleRadius(6.0f),
                        circleColor("#F59E0B"),
                        circleStrokeWidth(2.0f),
                        circleStrokeColor("#FFFFFF"),
                        circleOpacity(0.96f)
                    )
                )
                trainSource = source
                mapReady = true
                statusText.text = "Map ready · waiting for live train positions"
                installTrainTapListener(map)
                if (screenActive) refreshVehicles()
            }
        }
    }

    private fun installTrainTapListener(map: MapLibreMap) {
        map.addOnMapClickListener { latLng ->
            val screenPoint: PointF = map.projection.toScreenLocation(latLng)
            val feature = map.queryRenderedFeatures(screenPoint, arrayOf(TRAIN_LAYER_ID))
                .firstOrNull()

            if (feature == null) {
                false
            } else {
                val properties = feature.properties()
                val vehicleId = properties?.get("vehicle_id")?.asString ?: "Unknown"
                val tripId = properties?.get("trip_id")?.asString ?: "Unknown"
                val serviceCode = properties?.get("service_code")?.asString ?: "Unknown"
                val latitude = properties?.get("latitude")?.asDouble
                val longitude = properties?.get("longitude")?.asDouble

                val coordinateText = if (latitude != null && longitude != null) {
                    "\nPosition: %.5f, %.5f".format(Locale.US, latitude, longitude)
                } else {
                    ""
                }

                AlertDialog.Builder(this)
                    .setTitle(serviceCode)
                    .setMessage(
                        "Vehicle ID: $vehicleId\nTrip ID: $tripId$coordinateText\n\n" +
                            "This is the identifier and position published in the TfNSW feed."
                    )
                    .setPositiveButton("Close", null)
                    .show()
                true
            }
        }
    }

    private fun refreshVehicles() {
        if (requestInFlight || !screenActive || !mapReady) return
        requestInFlight = true
        statusText.text = "Updating live train positions…"

        worker.execute {
            try {
                val vehicles = feedClient.fetchVehicles()
                runOnUiThread {
                    latestVehicles = vehicles
                    trainSource?.setGeoJson(toFeatureCollectionJson(vehicles))
                    val time = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date())
                    statusText.text = "LIVE · ${vehicles.size} vehicles · updated $time"
                    detailsText.text = "${vehicles.size} TRAIN POSITIONS\nTap a marker to view its feed details."
                    requestInFlight = false
                    scheduleNextRefresh()
                }
            } catch (exception: Exception) {
                runOnUiThread {
                    val message = exception.message ?: "Unknown error"
                    statusText.text = "Feed error · $message"
                    detailsText.text = "Could not update train positions.\nThe app will retry automatically."
                    requestInFlight = false
                    scheduleNextRefresh()
                }
            }
        }
    }

    private fun scheduleNextRefresh() {
        mainHandler.removeCallbacks(refreshRunnable)
        if (screenActive) {
            mainHandler.postDelayed(refreshRunnable, REFRESH_INTERVAL_MS)
        }
    }

    private fun toFeatureCollectionJson(vehicles: List<TrackedVehicle>): String {
        val features = JSONArray()
        for (vehicle in vehicles) {
            val coordinates = JSONArray()
                .put(vehicle.longitude)
                .put(vehicle.latitude)
            val geometry = JSONObject()
                .put("type", "Point")
                .put("coordinates", coordinates)
            val properties = JSONObject()
                .put("vehicle_id", vehicle.vehicleId)
                .put("trip_id", vehicle.tripId)
                .put("route_id", vehicle.routeId)
                .put("service_code", vehicle.serviceCode)
                .put("latitude", vehicle.latitude)
                .put("longitude", vehicle.longitude)
                .put("timestamp", vehicle.timestampSeconds)
            features.put(
                JSONObject()
                    .put("type", "Feature")
                    .put("geometry", geometry)
                    .put("properties", properties)
            )
        }
        return JSONObject()
            .put("type", "FeatureCollection")
            .put("features", features)
            .toString()
    }

    private fun roundedBackground(color: Int, radiusDp: Int): GradientDrawable {
        return GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(radiusDp).toFloat()
        }
    }

    private fun dp(value: Int): Int =
        (value * resources.displayMetrics.density).toInt()

    override fun onStart() {
        super.onStart()
        mapView.onStart()
    }

    override fun onResume() {
        super.onResume()
        mapView.onResume()
        screenActive = true
        if (mapReady) {
            mainHandler.removeCallbacks(refreshRunnable)
            refreshVehicles()
        }
    }

    override fun onPause() {
        screenActive = false
        mainHandler.removeCallbacks(refreshRunnable)
        mapView.onPause()
        super.onPause()
    }

    override fun onStop() {
        mapView.onStop()
        super.onStop()
    }

    override fun onSaveInstanceState(outState: Bundle) {
        mapView.onSaveInstanceState(outState)
        super.onSaveInstanceState(outState)
    }

    override fun onLowMemory() {
        super.onLowMemory()
        mapView.onLowMemory()
    }

    override fun onDestroy() {
        mainHandler.removeCallbacksAndMessages(null)
        worker.shutdownNow()
        mapView.onDestroy()
        super.onDestroy()
    }

    companion object {
        private const val REFRESH_INTERVAL_MS = 15_000L
        private const val TRAIN_SOURCE_ID = "sydney-trains-source"
        private const val TRAIN_LAYER_ID = "sydney-trains-markers"

        private const val EMPTY_FEATURE_COLLECTION =
            "{\"type\":\"FeatureCollection\",\"features\":[]}"

        // OpenStreetMap's standard raster tiles. Keep attribution visible in the UI.
        private const val OSM_STYLE_JSON = """
            {
              "version": 8,
              "name": "OpenStreetMap",
              "sources": {
                "osm-raster": {
                  "type": "raster",
                  "tiles": ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
                  "tileSize": 256,
                  "attribution": "© OpenStreetMap contributors"
                }
              },
              "layers": [
                {
                  "id": "osm-base",
                  "type": "raster",
                  "source": "osm-raster",
                  "minzoom": 0,
                  "maxzoom": 19
                }
              ]
            }
        """
    }
}
