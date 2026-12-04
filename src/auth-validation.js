const { randomBytes, scryptSync, timingSafeEqual } = require("node:crypto");

function hashPassword(password, salt = randomBytes(16).toString("hex")) {
  return `${salt}:${scryptSync(password, salt, 64).toString("hex")}`;
}

function passwordMatches(password, storedPassword) {
  const [salt, storedHash] = String(storedPassword || "").split(":");
  if (!salt || !storedHash) return false;
  const hash = scryptSync(password, salt, 64);
  const expected = Buffer.from(storedHash, "hex");
  return expected.length === hash.length && timingSafeEqual(hash, expected);
}

function isAdult(day, month, year) {
  const birthDate = new Date(Number(year), Number(month) - 1, Number(day));
  if (
    !Number.isInteger(Number(day)) ||
    !Number.isInteger(Number(month)) ||
    !Number.isInteger(Number(year)) ||
    birthDate.getFullYear() !== Number(year) ||
    birthDate.getMonth() !== Number(month) - 1 ||
    birthDate.getDate() !== Number(day)
  )
    return false;
  const today = new Date();
  let age = today.getFullYear() - birthDate.getFullYear();
  const birthdayPassed =
    today.getMonth() > birthDate.getMonth() ||
    (today.getMonth() === birthDate.getMonth() &&
      today.getDate() >= birthDate.getDate());
  if (!birthdayPassed) age -= 1;
  return age >= 18;
}

function validateUserDetails(data) {
  const required = [
    "nombre",
    "apellidoPaterno",
    "apellidoMaterno",
    "genero",
    "correo",
    "telefono",
    "diaNacimiento",
    "mesNacimiento",
    "anioNacimiento",
  ];
  if (required.some((field) => !String(data[field] || "").trim()))
    return "Todos los datos personales son obligatorios.";
  const namePattern =
    /^[A-Za-zÁÉÍÓÚáéíóúÑñÜü]+(?:[ '-][A-Za-zÁÉÍÓÚáéíóúÑñÜü]+)*$/;
  if (
    ["nombre", "apellidoPaterno", "apellidoMaterno"].some(
      (field) => !namePattern.test(String(data[field]).trim()),
    )
  ) {
    return "Los nombres solo pueden contener letras, espacios, apóstrofes o guiones.";
  }
  if (
    ["nombre", "apellidoPaterno", "apellidoMaterno"].some(
      (field) =>
        String(data[field]).trim().length < 2 ||
        String(data[field]).trim().length > 50,
    )
  ) {
    return "Los nombres deben tener entre 2 y 50 caracteres.";
  }
  if (
    !/^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}$/.test(String(data.correo).trim()) ||
    String(data.correo).length > 120
  ) {
    return "El correo electrónico no es válido.";
  }
  if (!/^\d{10}$/.test(String(data.telefono).trim()))
    return "El teléfono debe contener exactamente 10 dígitos.";
  if (
    !["Hombre", "Mujer", "Personalizado", "Prefiero no decirlo"].includes(
      data.genero,
    )
  )
    return "Selecciona un género válido.";
  if (!isAdult(data.diaNacimiento, data.mesNacimiento, data.anioNacimiento))
    return "Debes tener al menos 18 años y una fecha válida.";
  return null;
}

function validateUsername(username) {
  return /^[A-Za-z0-9_.-]{3,30}$/.test(String(username || "").trim())
    ? null
    : "El usuario debe tener de 3 a 30 caracteres y solo usar letras, números, punto, guion o guion bajo.";
}

function validatePasswordConfirmation(data, required = false) {
  const password = String(data.password || "");
  const confirmation = String(data.confirmPassword || "");
  if (required && !password) return "La contraseña es obligatoria.";
  if (password && (password.length < 4 || password.length > 128))
    return "La contraseña debe tener entre 4 y 128 caracteres.";
  if (password && password !== confirmation)
    return "Las contraseñas no coinciden.";
  return null;
}


module.exports = { hashPassword, passwordMatches, validateUserDetails, validateUsername, validatePasswordConfirmation };
