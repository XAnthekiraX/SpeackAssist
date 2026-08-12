interface ErrorNoticeProps {
  message: string;
}

export function ErrorNotice({ message }: ErrorNoticeProps) {
  return (
    <p
      role="alert"
      data-testid="error-notice"
      className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-transcript text-danger"
    >
      {message}
    </p>
  );
}