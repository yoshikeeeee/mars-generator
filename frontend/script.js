const fileInput = document.getElementById("file-input");
const uploadArea = document.getElementById("upload-area");
const previewImage = document.getElementById("preview-image");
const previewPlaceholder = document.getElementById("preview-placeholder");
const resultImage = document.getElementById("result-image");
const resultPlaceholder = document.getElementById("result-placeholder");
const loading = document.getElementById("loading");
const generateBtn = document.getElementById("generate-btn");
const downloadLink = document.getElementById("download-link");
const errorMessage = document.getElementById("error-message");

let selectedFile = null;
let generatedObjectUrl = null;

function showError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = false;
}

function clearError() {
  errorMessage.hidden = true;
  errorMessage.textContent = "";
}

function handleFileSelection(file) {
  clearError();

  if (!file) {
    return;
  }

  const allowedTypes = ["image/png", "image/jpeg", "image/webp"];
  if (!allowedTypes.includes(file.type)) {
    showError("対応していない画像形式です。JPEG・PNG・WebP のいずれかを選択してください。");
    return;
  }

  selectedFile = file;
  const objectUrl = URL.createObjectURL(file);
  previewImage.src = objectUrl;
  previewImage.hidden = false;
  previewPlaceholder.hidden = true;
  generateBtn.disabled = false;

  resultImage.hidden = true;
  resultPlaceholder.hidden = false;
  downloadLink.hidden = true;
}

fileInput.addEventListener("change", (event) => {
  const file = event.target.files && event.target.files[0];
  handleFileSelection(file);
});

["dragover", "dragenter"].forEach((eventName) => {
  uploadArea.addEventListener(eventName, (event) => {
    event.preventDefault();
    uploadArea.classList.add("dragover");
  });
});

["dragleave", "dragend"].forEach((eventName) => {
  uploadArea.addEventListener(eventName, () => {
    uploadArea.classList.remove("dragover");
  });
});

uploadArea.addEventListener("drop", (event) => {
  event.preventDefault();
  uploadArea.classList.remove("dragover");
  const file = event.dataTransfer.files && event.dataTransfer.files[0];
  if (file) {
    fileInput.files = event.dataTransfer.files;
    handleFileSelection(file);
  }
});

generateBtn.addEventListener("click", async () => {
  if (!selectedFile) {
    return;
  }

  clearError();
  generateBtn.disabled = true;
  resultImage.hidden = true;
  resultPlaceholder.hidden = true;
  downloadLink.hidden = true;
  loading.hidden = false;

  const selectedTheme = document.querySelector('input[name="theme"]:checked');

  const formData = new FormData();
  formData.append("file", selectedFile);
  formData.append("theme", selectedTheme ? selectedTheme.value : "mars");

  try {
    const response = await fetch("/api/generate", {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      let detail = "画像の生成に失敗しました。もう一度お試しください。";
      try {
        const errorBody = await response.json();
        if (errorBody && errorBody.detail) {
          detail = errorBody.detail;
        }
      } catch (_) {
        // レスポンスがJSONでない場合はデフォルトメッセージを使用
      }
      throw new Error(detail);
    }

    const blob = await response.blob();
    if (generatedObjectUrl) {
      URL.revokeObjectURL(generatedObjectUrl);
    }
    generatedObjectUrl = URL.createObjectURL(blob);
    resultImage.src = generatedObjectUrl;
    resultImage.hidden = false;
    downloadLink.href = generatedObjectUrl;
    downloadLink.hidden = false;
  } catch (error) {
    resultPlaceholder.hidden = false;
    showError(error.message || "通信エラーが発生しました。ネットワークを確認してください。");
  } finally {
    loading.hidden = true;
    generateBtn.disabled = false;
  }
});
