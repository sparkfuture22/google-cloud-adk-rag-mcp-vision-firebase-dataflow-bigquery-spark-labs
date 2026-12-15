resource "google_compute_instance" "default" {
  project      = "qwiklabs-gcp-02-11584207bb2f"
  zone         = "us-central1-f"
  name         = "terraform"
  machine_type = "e2-medium"
  boot_disk {
    initialize_params {
      image = "debian-12"
    }
  }
  network_interface {
    network = "default"
    access_config {
    }
  }
}

