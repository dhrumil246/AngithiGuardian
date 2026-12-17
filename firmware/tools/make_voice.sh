#!/usr/bin/env bash
# Makes the device's Hindi voice clips with Amazon Polly (Kajal, neural) into data/.
# Then flash them with: pio run -t uploadfs
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data
say() {
  aws polly synthesize-speech --engine neural --voice-id Kajal --language-code hi-IN \
    --output-format mp3 --sample-rate 22050 --text "$2" "data/$1.mp3" > /dev/null
  echo "data/$1.mp3"
}
say bedtime  "अंगीठी जल रही है और दरवाज़ा बंद है। सोने से पहले अंगीठी बाहर रख दें, या खिड़की थोड़ी खोल दें।"
say watch    "कमरे में कार्बन मोनोऑक्साइड बढ़ रही है। खिड़की थोड़ी खोल दें।"
say wake     "उठिए! कमरे में ज़हरीली गैस है। खिड़की खोल दी गई है। उठकर बटन दबाइए।"
say danger   "ख़तरा! कमरे में ज़हरीली गैस बहुत ज़्यादा है। तुरंत कमरे से बाहर निकलिए।"
say announce "ध्यान दीजिए! घर के दूसरे कमरे में ज़हरीली गैस है। तुरंत जाकर देखिए।"
say test     "यह एक जाँच है। कृपया अब बटन दबाइए।"
