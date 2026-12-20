  #!/bin/bash -e
  echo "STARTUP-SCRIPT: START"
  # Copy the notebook and requirements.txt files from the storage bucket
  sudo -u jupyter gcloud storage cp gs://qwiklabs-gcp-02-1a9393b69cba-labconfig-bucket/model-armor-v1.0.0.ipynb /home/jupyter/model-armor.ipynb
  sudo -u jupyter gcloud storage cp gs://qwiklabs-gcp-02-1a9393b69cba-labconfig-bucket/example.pdf /home/jupyter/
  echo "STARTUP-SCRIPT: END"
