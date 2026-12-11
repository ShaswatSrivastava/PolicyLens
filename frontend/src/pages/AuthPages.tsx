import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { AlertCircle, ShieldCheck } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { useLanguage } from "@/context/LanguageContext";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { Input, Select } from "@/components/ui/Input";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginFormData = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();
  const [serverError, setServerError] = useState<string | null>(null);

  const from = (location.state as { from?: { pathname: string } })?.from?.pathname || "/dashboard";

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormData>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (data: LoginFormData) => {
    setServerError(null);
    try {
      await login(data.email, data.password);
      navigate(from, { replace: true });
    } catch (err: any) {
      setServerError(
        err?.response?.data?.detail || "Login failed. Please check your credentials."
      );
    }
  };

  const fillDemo = () => {
    setValue("email", "demo@policylens.in");
    setValue("password", "DemoPass@123");
  };

  return (
    <div className="mx-auto flex min-h-[75vh] max-w-md items-center px-4 py-12">
      <Card className="w-full">
        <CardContent className="p-8">
          <div className="mb-6 text-center">
            <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-[#FFF3EA] border border-[#F6D5BE] text-[#E86F1F]">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h1 className="text-xl font-bold text-[#1E242B]">
              {t("Sign in to PolicyLens", "PolicyLens में साइन इन करें")}
            </h1>
            <p className="mt-1 text-sm text-[#4A5568]">
              {t(
                "Access your saved eligibility reports and checklists",
                "अपनी सहेजी गई पात्रता रिपोर्ट और चेकलिस्ट देखें"
              )}
            </p>
          </div>

          {serverError && (
            <div className="mb-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{serverError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">
                {t("Email address", "ईमेल पता")}
              </label>
              <Input type="email" placeholder="you@example.com" {...register("email")} />
              {errors.email && (
                <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>
              )}
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">
                {t("Password", "पासवर्ड")}
              </label>
              <Input type="password" placeholder="••••••••" {...register("password")} />
              {errors.password && (
                <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>
              )}
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? t("Signing in...", "साइन इन हो रहा है...") : t("Sign In", "साइन इन करें")}
            </Button>
          </form>

          <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600 flex items-center justify-between gap-2">
            <span>{t("Demo citizen account available", "डेमो नागरिक खाता उपलब्ध")}</span>
            <button
              type="button"
              onClick={fillDemo}
              className="font-semibold text-blue-600 hover:text-blue-700"
            >
              {t("Auto-fill Demo", "डेमो भरें")}
            </button>
          </div>

          <p className="mt-6 text-center text-xs text-slate-500">
            {t("Don't have an account?", "खाता नहीं है?")}{" "}
            <Link to="/register" className="font-semibold text-blue-600 hover:text-blue-700">
              {t("Create one", "नया खाता बनाएं")}
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

const registerSchema = z.object({
  name: z.string().min(2, "Name must be at least 2 characters"),
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(8, "Password must be at least 8 characters"),
  preferred_language: z.enum(["en", "hi"]),
});

type RegisterFormData = z.infer<typeof registerSchema>;

export function RegisterPage() {
  const { register: registerUser } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterFormData>({
    resolver: zodResolver(registerSchema),
    defaultValues: { preferred_language: "en" },
  });

  const onSubmit = async (data: RegisterFormData) => {
    setServerError(null);
    try {
      await registerUser(
        data.name,
        data.email,
        data.password,
        data.preferred_language
      );
      navigate("/dashboard", { replace: true });
    } catch (err: any) {
      setServerError(
        err?.response?.data?.detail || "Registration failed. Please try again."
      );
    }
  };

  return (
    <div className="mx-auto flex min-h-[75vh] max-w-md items-center px-4 py-12">
      <Card className="w-full">
        <CardContent className="p-8">
          <div className="mb-6 text-center">
            <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-[#FFF3EA] border border-[#F6D5BE] text-[#E86F1F]">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <h1 className="text-xl font-bold text-[#1E242B]">
              {t("Create your PolicyLens account", "PolicyLens खाता बनाएं")}
            </h1>
            <p className="mt-1 text-sm text-[#4A5568]">
              {t(
                "Save scheme eligibility reports and track document checklists",
                "पात्रता रिपोर्ट सहेजें और दस्तावेज़ चेकलिस्ट ट्रैक करें"
              )}
            </p>
          </div>

          {serverError && (
            <div className="mb-4 flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
              <AlertCircle className="h-4 w-4 shrink-0" />
              <span>{serverError}</span>
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">
                {t("Full Name", "पूरा नाम")}
              </label>
              <Input placeholder="Aarav Sharma" {...register("name")} />
              {errors.name && (
                <p className="mt-1 text-xs text-rose-600">{errors.name.message}</p>
              )}
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">
                {t("Email address", "ईमेल पता")}
              </label>
              <Input type="email" placeholder="you@example.com" {...register("email")} />
              {errors.email && (
                <p className="mt-1 text-xs text-rose-600">{errors.email.message}</p>
              )}
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">
                {t("Password (min 8 chars)", "पासवर्ड (न्यूनतम 8 अक्षर)")}
              </label>
              <Input type="password" placeholder="••••••••" {...register("password")} />
              {errors.password && (
                <p className="mt-1 text-xs text-rose-600">{errors.password.message}</p>
              )}
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-700">
                {t("Preferred Language", "पसंदीदा भाषा")}
              </label>
              <Select {...register("preferred_language")}>
                <option value="en">English</option>
                <option value="hi">हिन्दी (Hindi)</option>
              </Select>
            </div>

            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting
                ? t("Creating account...", "खाता बन रहा है...")
                : t("Create Account", "खाता बनाएं")}
            </Button>
          </form>

          <p className="mt-6 text-center text-xs text-slate-500">
            {t("Already have an account?", "पहले से खाता है?")}{" "}
            <Link to="/login" className="font-semibold text-blue-600 hover:text-blue-700">
              {t("Sign in", "साइन इन करें")}
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
